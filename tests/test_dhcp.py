"""Passive DHCP listening: frame parsing, OS rules, storage and use by the rest of FNM."""

import struct

import pytest

from fnm import engine
from fnm.arpscan import Host
from fnm.classify import Evidence, classify
from fnm.db import connect, init_db
from fnm.dhcp import fingerprint, listener, packet, store
from fnm.dhcp.packet import Observation

ANDROID_MAC = "da:a1:19:00:00:01"
WIN_MAC = "00:15:5d:00:00:02"
APPLE_FP = [1, 121, 3, 6, 15, 108, 114, 119, 252, 95, 44, 46]


def opt(code: int, value: bytes) -> bytes:
    return bytes([code, len(value)]) + value


def bootp(mac: str, options: bytes, op: int = 1) -> bytes:
    chaddr = bytes.fromhex(mac.replace(":", "")) + b"\x00" * 10
    head = struct.pack("!BBBBIHH4s4s4s4s", op, 1, 6, 0, 0x1234, 0, 0x8000,
                       b"\0" * 4, b"\0" * 4, b"\0" * 4, b"\0" * 4)
    return head + chaddr + b"\0" * 192 + packet.MAGIC + options + b"\xff"


def frame(payload: bytes, sport: int = 68, dport: int = 67, vlan: bool = False,
          frag: int = 0, src_mac: str = ANDROID_MAC) -> bytes:
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 1, frag, 64, 17, 0,
                     b"\0\0\0\0", b"\xff\xff\xff\xff") + udp
    eth = b"\xff" * 6 + bytes.fromhex(src_mac.replace(":", ""))
    if vlan:
        eth += b"\x81\x00\x00\x0a"
    return eth + b"\x08\x00" + ip


def android_request() -> bytes:
    return frame(bootp(ANDROID_MAC, opt(53, b"\x03") + opt(12, b"Pixel-8")
                       + opt(60, b"android-dhcp-14") + opt(55, bytes([1, 3, 6, 15, 26, 28, 51, 58, 59, 43]))
                       + opt(50, bytes([192, 168, 1, 23]))))


# ------------------------------------------------------------------ parsing
def test_android_request():
    o = packet.parse_frame(android_request())
    assert o == Observation(mac=ANDROID_MAC, msg_type="request", hostname="Pixel-8",
                            vendor_class="android-dhcp-14", fingerprint="1,3,6,15,26,28,51,58,59,43",
                            requested_ip="192.168.1.23")


def test_windows_fqdn_name_and_vlan_tag():
    fqdn = bytes([0x05, 0, 0]) + b"\x0bDESKTOP-ANA\x04home\x00"     # E flag: DNS wire format
    o = packet.parse_frame(frame(bootp(WIN_MAC, opt(53, b"\x01") + opt(81, fqdn) + opt(60, b"MSFT 5.0")),
                                 vlan=True))
    assert o.msg_type == "discover" and o.hostname == "DESKTOP-ANA" and o.vendor_class == "MSFT 5.0"


def test_ignores_what_is_not_a_client_message():
    assert packet.parse_frame(frame(bootp(ANDROID_MAC, opt(53, b"\x02"), op=2))) is None   # server OFFER
    assert packet.parse_frame(frame(bootp(ANDROID_MAC, opt(53, b"\x05")))) is None          # ACK type
    assert packet.parse_frame(frame(bootp(ANDROID_MAC, opt(53, b"\x01")), dport=53)) is None
    assert packet.parse_frame(frame(bootp(ANDROID_MAC, opt(53, b"\x01")), frag=0x2000)) is None
    assert packet.parse_frame(frame(b"\x01" * 100)) is None
    assert packet.parse_frame(b"\x00" * 10) is None


def test_hostile_options_do_not_break_parsing():
    evil = opt(53, b"\x03") + opt(12, b"bad\x00\x1b[31mname\n") + bytes([60, 200]) + b"short"
    o = packet.parse_frame(frame(bootp(ANDROID_MAC, evil)))
    assert o.hostname == "bad[31mname" and o.vendor_class is None
    long = opt(53, b"\x03") + opt(12, b"x" * 255)
    assert len(packet.parse_frame(frame(bootp(ANDROID_MAC, long))).hostname) <= 64


def test_split_long_option_is_joined():
    o = packet.parse_options(opt(60, b"android-") + opt(60, b"dhcp-13") + b"\xff")
    assert o[60] == b"android-dhcp-13"


# ------------------------------------------------------------------ OS rules
@pytest.mark.parametrize("vendor,fp,expected", [
    ("android-dhcp-14", None, "Android 14"),
    ("MSFT 5.0", "1,3,6,15,31,33,43,44,46,47,119,121,249,252", "Windows"),
    ("dhcpcd-9.4.1:Linux-6.1.21-v8+:aarch64:Raspberry Pi 5", None, "Linux"),
    ("udhcp 1.36.1", None, "Linux (embedded)"),
    (None, ",".join(map(str, APPLE_FP)), "Apple"),
    (None, "1,121,3,6,15,119,252,95,44,46", "Apple"),
    (None, "1,28,2,3,15,6,119,12,44,47,26,121,42", None),
    ("Cisco AP c3700", None, None),
    (None, None, None),
])
def test_guess_os(vendor, fp, expected):
    assert fingerprint.guess_os(vendor, fp) == expected


def test_os_is_the_weakest_category_evidence():
    assert classify(Evidence(os="Android 14")).category == "phone"
    assert classify(Evidence(os="Windows")).category == "computer"
    assert classify(Evidence(os="Apple")) is None
    tv = classify(Evidence(os="Android 12", services=["_googlecast._tcp"]))
    assert tv.category != "phone"
    named = classify(Evidence(os="Android 12", hostname="PS5-123456"))
    assert named.category == "console"


# ------------------------------------------------------------------ storage
def test_record_keeps_known_values_and_limits_writes(conn):
    obs = packet.parse_frame(android_request())
    assert store.record(conn, obs, 1000)
    assert not store.record(conn, obs, 1100)                    # unchanged, recent
    assert store.record(conn, obs, 1000 + store.REFRESH)        # unchanged, refresh last_seen
    renew = Observation(mac=ANDROID_MAC, msg_type="request")     # a renewal says less
    store.record(conn, renew, 5000)
    row = conn.execute("SELECT * FROM dhcp_clients").fetchone()
    assert (row["hostname"], row["os"], row["first_seen"], row["last_seen"]) == (
        "Pixel-8", "Android 14", 1000, 5000)


def test_new_device_is_named_and_classified_at_once(conn):
    store.record(conn, packet.parse_frame(android_request()), 1000)
    engine.apply_scan(conn, [Host("192.168.1.23", "00:00:5e:00:53:01", "x")], ts=900)   # baseline
    engine.apply_scan(conn, [Host("192.168.1.23", ANDROID_MAC, None)], ts=1010)
    d = conn.execute("SELECT * FROM devices WHERE mac=?", (ANDROID_MAC,)).fetchone()
    assert (d["hostname"], d["hostname_source"], d["os"]) == ("Pixel-8", "dhcp", "Android 14")
    assert (d["category"], d["category_source"], d["category_reason"]) == ("phone", "auto", "hostname:Pixel-8")


def test_resolver_applies_later_dhcp_to_known_devices(cfg, conn):
    from fnm.names.resolver import Resolver
    engine.apply_scan(conn, [Host("192.168.1.30", WIN_MAC, None)], ts=1000)
    r = Resolver(cfg, conn, lookup=lambda mac, ip: {})
    r.run_once()
    store.record(conn, Observation(mac=WIN_MAC, msg_type="request", hostname="DESKTOP-ANA",
                                   vendor_class="MSFT 5.0"), r._dhcp_since + 1)
    r.run_once()
    d = conn.execute("SELECT * FROM devices WHERE mac=?", (WIN_MAC,)).fetchone()
    assert (d["hostname"], d["os"], d["category"]) == ("DESKTOP-ANA", "Windows", "computer")


def test_merged_mac_shares_dhcp_data(conn):
    engine.apply_scan(conn, [Host("192.168.1.40", "00:00:5e:00:53:40", None)], ts=1000)
    dev = conn.execute("SELECT id FROM devices").fetchone()[0]
    conn.execute("INSERT INTO device_macs(mac, device_id, first_seen, last_seen) VALUES (?, ?, 1, 1)",
                 (ANDROID_MAC, dev))
    store.record(conn, packet.parse_frame(android_request()), 2000)
    assert store.devices_heard_since(conn, 1500) == [dev]
    assert store.apply(conn, dev, 2000)
    assert conn.execute("SELECT os FROM devices WHERE id=?", (dev,)).fetchone()[0] == "Android 14"


def test_listener_handles_frames_and_reports_state(conn):
    lst = listener.Listener(conn)
    assert lst.handle(android_request(), ts=1000)
    assert not lst.handle(b"garbage")
    assert (lst.packets, lst.stored) == (1, 1)
    listener.set_state(conn, status="listening", iface="eth0")
    assert listener.get_state(conn)["iface"] == "eth0"


def test_bpf_program_is_well_formed():
    raw = b"".join(struct.pack("HBBI", *ins) for ins in listener.BPF)
    assert len(raw) == 8 * len(listener.BPF)
    assert listener.BPF[-2] == (0x06, 0, 0, 0x00040000) and listener.BPF[-1][0] == 0x06


def test_alert_shows_the_operating_system():
    from fnm.notify.messages import render
    _, rows = render({"type": "device_new", "data": {}},
                     {"mac": ANDROID_MAC, "ip": "192.168.1.23", "os": "Android 14", "trust": "pending"}, "es")
    assert ("Sistema", "Android 14") in rows


def test_simulation_feeds_dhcp(cfg, conn):
    from fnm.scanner import Scanner
    Scanner(cfg, conn).run_once()
    Scanner(cfg, conn).run_once()
    assert conn.execute("SELECT COUNT(*) FROM dhcp_clients").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE os='Windows'").fetchone()[0] == 1


def test_api_detail_and_settings_include_dhcp(cfg):
    from fastapi.testclient import TestClient

    from fnm.web.app import create_app
    from tests.test_api import do_setup
    with TestClient(create_app(cfg, start_background=False)) as c:
        do_setup(c, cfg)
        conn = connect(cfg.db_path)
        init_db(conn)
        store.record(conn, packet.parse_frame(android_request()), 1000)
        engine.apply_scan(conn, [Host("192.168.1.23", ANDROID_MAC, None)], ts=1010)
        dev = conn.execute("SELECT id FROM devices WHERE mac=?", (ANDROID_MAC,)).fetchone()[0]
        d = c.get(f"/api/devices/{dev}").json()
        assert d["os"] == "Android 14" and d["dhcp"]["vendor_class"] == "android-dhcp-14"
        s = c.get("/api/settings").json()
        assert s["settings"]["dhcp_listen"] is True and s["dhcp"]["clients"] == 1
        assert c.put("/api/settings", json={"dhcp_listen": False}).status_code == 200


def test_generic_dhcp_name_does_not_hide_a_specific_one(conn):
    """Seen on a real network: DHCP said "iPhone", mDNS had said "iPhone-18PM-Ana"."""
    from fnm.names import store as names_store
    engine.apply_scan(conn, [Host("192.168.1.12", ANDROID_MAC, None)], ts=1000)
    dev = conn.execute("SELECT id FROM devices").fetchone()[0]
    names_store.save(conn, dev, {"mdns": "iPhone-18PM-Ana"}, 1000)
    names_store.save(conn, dev, {"dhcp": "iPhone"}, 2000)
    assert conn.execute("SELECT hostname, hostname_source FROM devices").fetchone()[:] == (
        "iPhone-18PM-Ana", "mdns")
    names_store.save(conn, dev, {"dhcp": "Pixel-de-Ana"}, 3000)          # specific: DHCP wins again
    assert conn.execute("SELECT hostname FROM devices").fetchone()[0] == "Pixel-de-Ana"


def test_known_device_is_reclassified_when_its_vendor_appears(conn):
    engine.apply_scan(conn, [Host("192.168.1.24", "4c:a9:19:1a:31:e3", None)], ts=1000)
    assert conn.execute("SELECT category FROM devices").fetchone()[0] == "unknown"
    engine.apply_scan(conn, [Host("192.168.1.24", "4c:a9:19:1a:31:e3", "Tuya Smart Inc.")], ts=2000)
    assert conn.execute("SELECT category, category_reason FROM devices").fetchone()[:] == (
        "smart_home", "vendor:Tuya Smart Inc.")


def test_resolver_reclassifies_everything_once_at_start(cfg, conn):
    from fnm.names.resolver import Resolver
    conn.execute("INSERT INTO devices(mac, ip, vendor, first_seen, last_seen, presence, trust,"
                 " is_random_mac, created_at, updated_at) VALUES ('f8:d5:54:e8:f3:8c', '192.168.1.8',"
                 " 'GD Midea Air-Conditioning Equipment Co.,Ltd.', 1, 1, 'offline', 'pending', 0, 1, 1)")
    Resolver(cfg, conn, lookup=lambda mac, ip: {}).run_once()
    assert conn.execute("SELECT category FROM devices").fetchone()[0] == "smart_home"


def test_resolver_restores_specific_names_at_start(cfg, conn):
    from fnm.names.resolver import Resolver
    engine.apply_scan(conn, [Host("192.168.1.12", ANDROID_MAC, None)], ts=1000)
    dev = conn.execute("SELECT id FROM devices").fetchone()[0]
    conn.execute("INSERT INTO device_names VALUES (?, 'mdns', 'iPhone-18PM-Ana', 1, 1),"
                 " (?, 'dhcp', 'iPhone', 2, 2)", (dev, dev))
    conn.execute("UPDATE devices SET hostname='iPhone', hostname_source='dhcp'")   # as 0.5-dev left it
    Resolver(cfg, conn, lookup=lambda mac, ip: {}).run_once()
    assert conn.execute("SELECT hostname FROM devices").fetchone()[0] == "iPhone-18PM-Ana"
