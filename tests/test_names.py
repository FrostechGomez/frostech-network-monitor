import socket
import struct
import threading

import pytest

from fnm import settings
from fnm.arpscan import Host
from fnm.engine import apply_scan
from fnm.names import dns, dnswire, leases, mdns, netbios, store
from fnm.names.clean import clean_name
from fnm.names.resolver import Resolver

A = Host("192.168.1.10", "00:11:22:33:44:01", "Vendor A")
B = Host("192.168.1.11", "00:11:22:33:44:02", "Vendor B")


# ---------------------------------------------------------------- helpers
def ptr_response(query: bytes, target: str, txid=None) -> bytes:
    """Answer ``query`` with one PTR record, using a compression pointer."""
    qid = struct.unpack("!H", query[:2])[0] if txid is None else txid
    question = query[12:]
    header = struct.pack("!HHHHHH", qid, 0x8400, 1, 1, 0, 0)
    rdata = b"".join(bytes([len(p)]) + p.encode() for p in target.split(".")) + b"\x00"
    answer = b"\xc0\x0c" + struct.pack("!HHIH", 12, 1, 120, len(rdata)) + rdata
    return header + question + answer


def nbstat_response(txid: int, names: list[tuple[str, int, int]]) -> bytes:
    header = struct.pack("!HHHHHH", txid, 0x8400, 0, 1, 0, 0)
    rr_name = b"\x20" + b"CK" + b"AA" * 15 + b"\x00"
    table = bytes([len(names)]) + b"".join(
        n.ljust(15).encode() + bytes([suffix]) + struct.pack("!H", flags) for n, suffix, flags in names)
    table += b"\x00" * 46  # statistics
    return header + rr_name + struct.pack("!HHIH", 0x21, 1, 0, len(table)) + table


class FakeUDP:
    """UDP server on 127.0.0.1 answering with ``reply(request)``."""

    def __init__(self, reply):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.reply = reply
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            data, addr = self.sock.recvfrom(4096)
            out = self.reply(data)
            if out:
                self.sock.sendto(out, addr)
        except OSError:
            pass

    def close(self):
        self.sock.close()


# ---------------------------------------------------------------- clean
@pytest.mark.parametrize("raw,expected", [
    ("MacBook-de-Ana.local.", "MacBook-de-Ana"),
    ("printer.lan", "printer"),
    ("  NAS\x00\x07 ", "NAS"),
    ("*", None), ("", None), (None, None), ("localhost", None),
    ("192-168-1-10", None), ("10.1.168.192.in-addr.arpa", None),
    ("x" * 100, "x" * 64),
])
def test_clean_name(raw, expected):
    assert clean_name(raw, "192.168.1.10") == expected


# ---------------------------------------------------------------- wire formats
def test_dns_ptr_roundtrip_with_compression():
    txid, q = dnswire.build_query(dnswire.reverse_name("192.168.1.10"), txid=0x1234)
    assert b"\x0210\x011\x03168\x03192\x07in-addr\x04arpa\x00" in q
    assert dnswire.parse_ptr_answers(ptr_response(q, "laptop.local"), txid) == ["laptop.local"]
    with pytest.raises(dnswire.DNSFormatError):
        dnswire.parse_ptr_answers(ptr_response(q, "x.local", txid=0x9999), txid)
    with pytest.raises(dnswire.DNSFormatError):
        dnswire.parse_ptr_answers(q, txid)  # a query is not a response


def test_dns_pointer_loop_is_rejected():
    pkt = struct.pack("!HHHHHH", 1, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c"
    with pytest.raises(dnswire.DNSFormatError):
        dnswire.parse_ptr_answers(pkt, 1)


def test_netbios_parse_picks_unique_workstation_name():
    txid, q = netbios.build_query(txid=7)
    assert q[12] == 0x20 and q[13:15] == b"CK" and q[-4:] == b"\x00\x21\x00\x01"
    resp = nbstat_response(7, [("WORKGROUP", 0x00, 0x8400), ("OFFICE-PC", 0x20, 0x0400),
                               ("OFFICE-PC", 0x00, 0x0400)])
    assert netbios.parse_response(resp, 7) == "OFFICE-PC"
    with pytest.raises(ValueError):
        netbios.parse_response(resp, 8)


# ---------------------------------------------------------------- lookups over UDP
def test_mdns_lookup_against_fake_responder(monkeypatch):
    srv = FakeUDP(lambda q: ptr_response(q, "Sala-TV.local"))
    monkeypatch.setattr(mdns, "PORT", srv.port)
    try:
        assert mdns.lookup("127.0.0.1", timeout=1.0) == "Sala-TV"
    finally:
        srv.close()


def test_netbios_lookup_against_fake_responder(monkeypatch):
    srv = FakeUDP(lambda q: nbstat_response(struct.unpack("!H", q[:2])[0], [("NAS01", 0, 0x0400)]))
    monkeypatch.setattr(netbios, "PORT", srv.port)
    try:
        assert netbios.lookup("127.0.0.1", timeout=1.0) == "NAS01"
    finally:
        srv.close()


def test_lookup_timeout_returns_none(monkeypatch):
    srv = FakeUDP(lambda q: None)  # never answers
    monkeypatch.setattr(mdns, "PORT", srv.port)
    try:
        assert mdns.lookup("127.0.0.1", timeout=0.2) is None
    finally:
        srv.close()


def test_dns_nameserver_and_lookup(tmp_path, monkeypatch):
    rc = tmp_path / "resolv.conf"
    rc.write_text("# x\nnameserver fe80::1\nnameserver 127.0.0.1\n")
    assert dns.nameserver(rc) == "127.0.0.1"
    assert dns.nameserver(tmp_path / "missing") is None
    srv = FakeUDP(lambda q: ptr_response(q, "desk.example.lan"))
    import fnm.names.udp as udp
    real = udp.exchange
    monkeypatch.setattr(dns, "exchange", lambda h, p, payload, t, parse: real(h, srv.port, payload, t, parse))
    try:
        assert dns.lookup("192.168.1.10", "127.0.0.1") == "desk"
        assert dns.lookup("192.168.1.10", None) is None
    finally:
        srv.close()


# ---------------------------------------------------------------- leases
def test_parse_dnsmasq():
    text = ("1764590000 00:11:22:33:44:01 192.168.1.10 laptop 01:00:11:22:33:44:01\n"
            "1764590000 00:11:22:33:44:02 192.168.1.11 * *\n")
    assert leases.parse(text) == {"00:11:22:33:44:01": "laptop"}


def test_parse_isc_dhcpd():
    text = '''lease 192.168.1.10 {
  binding state active;
  hardware ethernet 00:11:22:33:44:01;
  client-hostname "old-name";
}
lease 192.168.1.10 {
  binding state active;
  hardware ethernet 00:11:22:33:44:01;
  client-hostname "new-name";
}
lease 192.168.1.12 {
  binding state free;
  hardware ethernet 00:11:22:33:44:03;
  client-hostname "gone";
}'''
    assert leases.parse(text) == {"00:11:22:33:44:01": "new-name"}


def test_parse_kea_csv():
    text = ("address,hwaddr,client_id,valid_lifetime,expire,subnet_id,fqdn_fwd,fqdn_rev,hostname,state\n"
            "192.168.1.10,00:11:22:33:44:01,,3600,1764590000,1,0,0,tv.home.arpa,0\n"
            "192.168.1.11,00:11:22:33:44:02,,3600,1764590000,1,0,0,expired,2\n")
    assert leases.parse(text) == {"00:11:22:33:44:01": "tv"}


def test_lease_file_cache_and_errors(tmp_path):
    p = tmp_path / "dnsmasq.leases"
    p.write_text("1 00:11:22:33:44:01 192.168.1.10 one *\n")
    lf = leases.LeaseFile(str(p))
    assert lf.names() == {"00:11:22:33:44:01": "one"} and lf.error is None
    p.write_text("1 00:11:22:33:44:01 192.168.1.10 two-longer *\n")
    assert lf.names() == {"00:11:22:33:44:01": "two-longer"}
    p.unlink()
    assert lf.names() == {} and "dnsmasq.leases" in lf.error
    assert leases.LeaseFile("").names() == {} and not leases.LeaseFile("").configured


# ---------------------------------------------------------------- store + resolver
def dev(conn, mac):
    return dict(conn.execute("SELECT * FROM devices WHERE mac=?", (mac,)).fetchone())


def test_store_priority_and_change_event(conn):
    apply_scan(conn, [A], ts=1000)
    d = dev(conn, A.mac)["id"]
    store.save(conn, d, {"dns": "a-dns", "netbios": "A-NB"}, 2000)
    assert dev(conn, A.mac)["hostname"] == "A-NB"
    store.save(conn, d, {"dhcp": "a-dhcp"}, 2100)
    row = dev(conn, A.mac)
    assert (row["hostname"], row["hostname_source"]) == ("a-dhcp", "dhcp")
    ev = conn.execute("SELECT * FROM events WHERE type='hostname_changed'").fetchall()
    assert len(ev) == 1 and ev[0]["notified"] == store.SILENT
    assert store.save(conn, d, {"dhcp": "a-dhcp"}, 2200) is False   # unchanged: no write


class FakeLeases:
    configured = True
    error = None

    def __init__(self, names):
        self._n = names

    def names(self):
        return self._n


def test_resolver_cycle(cfg, conn):
    from dataclasses import replace
    cfg = replace(cfg, simulation=False)
    apply_scan(conn, [A, B], ts=1000)
    calls = []

    def lookup(mac, ip):
        calls.append(mac)
        return {"mdns": "a-mdns"} if mac == A.mac else {}

    r = Resolver(cfg, conn, lookup=lookup, leases=FakeLeases({B.mac: "b-lease"}))
    out = r.run_once()
    assert out["checked"] == 2 and out["resolved"] == 2
    assert dev(conn, A.mac)["hostname"] == "a-mdns"
    assert dev(conn, B.mac)["hostname"] == "b-lease"
    assert dev(conn, A.mac)["names_checked_at"] is not None
    # Nothing due on the next cycle: names are fresh.
    calls.clear()
    assert r.run_once()["checked"] == 0 and calls == []
    state = conn.execute("SELECT * FROM resolver_state").fetchone()
    assert state["status"] == "idle" and state["last_resolved"] == 0
    # Disabled: no lookups at all.
    settings.update(conn, {"names_enabled": False})
    conn.execute("UPDATE devices SET names_checked_at=NULL")
    assert r.run_once()["status"] == "disabled" and calls == []


def test_resolver_respects_sources(cfg, conn):
    from dataclasses import replace
    cfg = replace(cfg, simulation=False)
    apply_scan(conn, [A], ts=1000)
    settings.update(conn, {"names_sources": ["dhcp"], "identify_enabled": False})
    called = []
    r = Resolver(cfg, conn, lookup=lambda m, i: called.append(m) or {}, leases=FakeLeases({}))
    assert r.run_once()["checked"] == 0 and called == []


def test_resolver_simulation(cfg, conn):
    from fnm import simulator
    apply_scan(conn, simulator.scan(0).hosts, ts=1000)
    Resolver(cfg, conn).run_once()
    nas = dev(conn, "00:00:5e:00:53:10")
    assert (nas["hostname"], nas["hostname_source"]) == ("sim-nas", "dhcp")


def test_names_settings_validation(conn):
    with pytest.raises(settings.SettingsError):
        settings.update(conn, {"names_sources": ["mdns", "wins"]})
    with pytest.raises(settings.SettingsError):
        settings.update(conn, {"names_sources": ["mdns", "mdns"]})
    settings.update(conn, {"names_sources": [], "names_refresh_hours": 24})


def test_scan_is_never_blocked_by_slow_lookups(cfg, conn):
    """Lookups run with no transaction open, so a scan can commit meanwhile."""
    import time
    from dataclasses import replace
    from fnm.db import connect
    cfg = replace(cfg, simulation=False)
    apply_scan(conn, [A], ts=1000)
    scan_conn = connect(cfg.db_path)
    scan_conn.execute("PRAGMA busy_timeout=100")   # would fail fast if the resolver held a lock
    took = []

    def slow_lookup(mac, ip):
        t0 = time.monotonic()
        apply_scan(scan_conn, [A, B], ts=1300)
        took.append(time.monotonic() - t0)
        return {"mdns": "a"}

    Resolver(cfg, conn, lookup=slow_lookup, leases=FakeLeases({})).run_once()
    assert took and took[0] < 0.5
    assert dev(conn, B.mac)["id"]
