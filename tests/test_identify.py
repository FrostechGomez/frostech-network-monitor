"""0.4 · automatic identification: DNS-SD, SSDP/UPnP and classification rules."""

import http.server
import socket
import struct
import threading

import pytest

from fnm import devices as dev_ops
from fnm import settings
from fnm.arpscan import Host
from fnm.classify import Evidence, classify
from fnm.engine import apply_scan
from fnm.names import dnssd, dnswire, ssdp, store
from fnm.names.resolver import Found, Resolver


# ---------------------------------------------------------------- packet helpers
def _name(n: str) -> bytes:
    return b"".join(bytes([len(p)]) + p.encode() for p in n.split(".") if p) + b"\x00"


def _rr(owner: str, rtype: int, rdata: bytes) -> bytes:
    return _name(owner) + struct.pack("!HHIH", rtype, 1, 120, len(rdata)) + rdata


def _txt(**kv) -> bytes:
    return b"".join(bytes([len(s)]) + s for s in (f"{k}={v}".encode() for k, v in kv.items()))


def response(query: bytes, answers: list[bytes], additionals: list[bytes] = ()) -> bytes:
    qid = struct.unpack("!H", query[:2])[0]
    header = struct.pack("!HHHHHH", qid, 0x8400, 1, len(answers), 0, len(additionals))
    return header + query[12:] + b"".join(answers) + b"".join(additionals)


def qname(query: bytes) -> str:
    off, labels = 12, []
    while query[off]:
        n = query[off]
        labels.append(query[off + 1:off + 1 + n].decode())
        off += 1 + n
    return ".".join(labels)


class Responder:
    """UDP responder on 127.0.0.1 answering every query with ``reply(query)``."""

    def __init__(self, reply):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.reply = reply
        self.queries: list[str] = []
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(4096)
            except OSError:
                return
            self.queries.append(qname(data))
            out = self.reply(data)
            if out:
                self.sock.sendto(out, addr)

    def close(self):
        self.sock.close()


def chromecast(query: bytes) -> bytes | None:
    q = qname(query)
    if q == dnssd.ENUM:
        return response(query, [_rr(dnssd.ENUM, dnswire.PTR, _name("_googlecast._tcp.local")),
                                _rr(dnssd.ENUM, dnswire.PTR, _name("_spotify-connect._tcp.local")),
                                _rr(dnssd.ENUM, dnswire.PTR, _name("bad type.local"))])
    if q == "_googlecast._tcp.local":
        inst = "Salon-abc123._googlecast._tcp.local"
        return response(query, [_rr(q, dnswire.PTR, _name(inst))],
                        [_rr(inst, dnswire.TXT, _txt(id="abc", md="Chromecast Ultra", fn="Salón"))])
    return None


# ---------------------------------------------------------------- DNS-SD
def test_dnssd_lookup_against_fake_responder(monkeypatch):
    srv = Responder(chromecast)
    monkeypatch.setattr(dnssd, "PORT", srv.port)
    try:
        found = dnssd.lookup("127.0.0.1", timeout=1.0)
    finally:
        srv.close()
    assert found.types == {"_googlecast._tcp": "Salon-abc123", "_spotify-connect._tcp": None}
    assert found.model == "Chromecast Ultra"
    assert srv.queries == [dnssd.ENUM, "_googlecast._tcp.local"]   # bounded follow-ups


def test_dnssd_silent_device(monkeypatch):
    srv = Responder(lambda q: None)
    monkeypatch.setattr(dnssd, "PORT", srv.port)
    try:
        found = dnssd.lookup("127.0.0.1", timeout=0.2)
    finally:
        srv.close()
    assert found.types == {} and found.model is None
    assert srv.queries == [dnssd.ENUM]          # no follow-up questions


def test_parse_records_reads_txt_and_ignores_garbage():
    _, q = dnswire.build_query("_ipp._tcp.local", txid=9)
    inst = "Printer._ipp._tcp.local"
    pkt = response(q, [_rr("_ipp._tcp.local", dnswire.PTR, _name(inst))],
                   [_rr(inst, dnswire.TXT, _txt(ty="HP LaserJet M110w", rp="ipp/print"))])
    recs = dnswire.parse_records(pkt, 9)
    assert dnssd.parse_detail(recs, "_ipp._tcp") == ("Printer", "HP LaserJet M110w")
    with pytest.raises(ValueError):
        dnswire.parse_records(pkt[:-3], 9)       # truncated rdata


# ---------------------------------------------------------------- SSDP / UPnP
DESC = b"""<?xml version="1.0"?>
<root xmlns="urn:schemas-upnp-org:device-1-0">
  <specVersion><major>1</major><minor>0</minor></specVersion>
  <device>
    <deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType>
    <friendlyName>Living room</friendlyName>
    <manufacturer>LG Electronics</manufacturer>
    <modelName>OLED55C1</modelName>
    <serialNumber>should-not-be-kept</serialNumber>
  </device>
</root>"""


def test_ssdp_parse_response_only_trusts_the_sender():
    ok = b"HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nLocation: http://192.168.1.20:1400/xml/desc.xml\r\n\r\n"
    assert ssdp.parse_response(ok, "192.168.1.20") == "http://192.168.1.20:1400/xml/desc.xml"
    assert ssdp.parse_response(ok, "192.168.1.21") is None          # points elsewhere
    assert ssdp.parse_response(ok.replace(b"http://", b"https://"), "192.168.1.20") is None
    assert ssdp.parse_response(b"NOTIFY * HTTP/1.1\r\n\r\n", "192.168.1.20") is None


def test_ssdp_parse_description():
    d = ssdp.parse_description(DESC)
    assert d == {"deviceType": "urn:schemas-upnp-org:device:MediaRenderer:1",
                 "friendlyName": "Living room", "manufacturer": "LG Electronics",
                 "modelName": "OLED55C1"}


@pytest.mark.parametrize("body", [
    b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]><root><device/></root>',
    b'<root><device><friendlyName>&xxe;</friendlyName></device></root><!ENTITY x SYSTEM "file:///etc/passwd">',
    b"<root><device>" + b"A" * (ssdp.MAX_BYTES + 1) + b"</device></root>",
    b"<root><notdevice/></root>",
    b"not xml at all",
])
def test_ssdp_rejects_hostile_or_broken_xml(body):
    with pytest.raises(ssdp.DescriptionError):
        ssdp.parse_description(body)


class _Handler(http.server.BaseHTTPRequestHandler):
    routes: dict = {}

    def do_GET(self):  # noqa: N802
        code, body, headers = self.routes.get(self.path, (404, b"", {}))
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def http_srv():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_ssdp_fetch(http_srv):
    port = http_srv.server_address[1]
    _Handler.routes = {"/desc.xml": (200, DESC, {}),
                       "/moved": (302, b"", {"Location": "http://203.0.113.5/x.xml"})}
    assert ssdp.fetch(f"http://127.0.0.1:{port}/desc.xml", "127.0.0.1")["modelName"] == "OLED55C1"
    assert ssdp.fetch(f"http://127.0.0.1:{port}/moved", "127.0.0.1") == {}     # no redirects
    assert ssdp.fetch(f"http://127.0.0.1:{port}/desc.xml", "192.0.2.1") == {}  # host mismatch


# ---------------------------------------------------------------- classification
@pytest.mark.parametrize("ev, category, kind", [
    (Evidence(services=["_ipp._tcp", "_http._tcp"]), "printer", "mdns"),
    (Evidence(services=["_googlecast._tcp"], model="Chromecast"), "media", "model"),
    (Evidence(services=["_googlecast._tcp"], model="Google Nest Mini"), "speaker", "model"),
    (Evidence(services=["_airplay._tcp"], model="AppleTV11,1"), "media", "model"),
    (Evidence(services=["_airplay._tcp"], hostname="Anas-MacBook-Pro"), "laptop", "hostname"),
    (Evidence(services=["_hap._tcp"]), "smart_home", "mdns"),
    (Evidence(upnp_type="urn:schemas-upnp-org:device:InternetGatewayDevice:1"), "router", "upnp"),
    (Evidence(upnp_type="urn:schemas-upnp-org:device:MediaRenderer:1", manufacturer="LG Electronics"), "tv", "upnp"),
    (Evidence(upnp_type="urn:schemas-upnp-org:device:ZonePlayer:1"), "speaker", "upnp"),
    (Evidence(hostname="Juans-iPhone"), "phone", "hostname"),
    (Evidence(hostname="DESKTOP-4F7K2QX"), "computer", "hostname"),
    (Evidence(hostname="HP3C52A1"), "printer", "hostname"),
    (Evidence(hostname="android-5f3a9c0d1e2b"), "phone", "hostname"),
    (Evidence(hostname="ESP_A1B2C3"), "iot", "hostname"),
    (Evidence(hostname="shellyplug-s-1234"), "smart_home", "hostname"),
    (Evidence(hostname="cam-entrada"), "camera", "hostname"),
    (Evidence(vendor="Espressif Inc."), "iot", "vendor"),
    (Evidence(vendor="Hangzhou Hikvision Digital Technology"), "camera", "vendor"),
    (Evidence(vendor="Synology Incorporated"), "nas", "vendor"),
    # Seen on a real network (0.4 test on the Pi):
    (Evidence(services=["_spotify-connect._tcp"], hostname="PS5-BD5062"), "console", "hostname"),
    (Evidence(services=["_spotify-connect._tcp"], vendor="Amazon Technologies Inc."), "speaker", "mdns"),
    (Evidence(services=["_airplay._tcp", "_raop._tcp"], model="Mac16,12",
              hostname="MacBook-Air-de-Ana"), "laptop", "hostname"),
    (Evidence(model="Mac16,12"), "computer", "model"),
    (Evidence(services=["_smb._tcp", "_zimaos._tcp", "_ssh._tcp"], model="ZimaCube"), "nas", "mdns"),
    (Evidence(services=["_home-assistant._tcp"], hostname="ZIMABOARD2"), "server", "mdns"),
    (Evidence(services=["_airplay._tcp"], model="65QM64L"), "media", "mdns"),
    # Vendors that the up-to-date IEEE database now resolves on the same network:
    (Evidence(vendor="Fiberhome Telecommunication Technologies Co.,LTD"), "router", "vendor"),
    (Evidence(vendor="Shenzhen Intellirocks Tech. Co. Ltd."), "smart_home", "vendor"),
    (Evidence(vendor="GD Midea Air-Conditioning Equipment Co.,Ltd."), "smart_home", "vendor"),
    (Evidence(vendor="Sony Interactive Entertainment Inc."), "console", "vendor"),
])
def test_classify_rules(ev, category, kind):
    g = classify(ev)
    assert g is not None and (g.category, g.reason.split(":")[0]) == (category, kind)


@pytest.mark.parametrize("ev", [
    Evidence(), Evidence(hostname="camila-laptop-old"), Evidence(vendor="Apple, Inc."),
    Evidence(vendor="Spring Corp"), Evidence(services=["_http._tcp", "_ssh._tcp"]),
])
def test_classify_stays_quiet_without_evidence(ev):
    g = classify(ev)
    assert g is None or g.category != "camera"
    if ev.vendor in ("Apple, Inc.", "Spring Corp") or not (ev.hostname or ev.services):
        assert g is None


# ---------------------------------------------------------------- resolver + store
def dev(conn, mac):
    return dict(conn.execute("SELECT * FROM devices WHERE mac=?", (mac,)).fetchone())


def test_resolver_identifies_simulated_network(cfg, conn):
    from fnm import simulator
    apply_scan(conn, simulator.scan(0).hosts, ts=1000)
    Resolver(cfg, conn).run_once()
    expect = {"00:00:5e:00:53:01": "router", "00:00:5e:00:53:10": "nas",
              "00:00:5e:00:53:12": "printer", "00:00:5e:00:53:15": "smart_home",
              "00:00:5e:00:53:17": "camera"}
    for mac, cat in expect.items():
        d = dev(conn, mac)
        assert (d["category"], d["category_source"]) == (cat, "auto"), mac
        assert d["category_reason"]
    printer = dev(conn, "00:00:5e:00:53:12")
    assert printer["model"] == "SIM LaserJet 100"
    assert conn.execute("SELECT COUNT(*) FROM device_services WHERE device_id=?",
                        (printer["id"],)).fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM events WHERE type='device_classified' AND notified=2"
                        ).fetchone()[0] >= len(expect)


def test_user_category_is_never_overridden(cfg, conn):
    a = Host("192.168.1.30", "00:11:22:33:44:30", "Espressif Inc.")
    apply_scan(conn, [a], ts=1000)
    d = dev(conn, a.mac)
    r = Resolver(cfg, conn, lookup=lambda m, i: Found(services={"mdns": {"_ipp._tcp": None}}),
                 leases=_NoLeases())
    r.run_once()
    assert dev(conn, a.mac)["category"] == "printer"
    dev_ops.update(conn, d["id"], {"category": "tv"}, "user:t")
    assert dev(conn, a.mac)["category_source"] == "user"
    conn.execute("UPDATE devices SET names_checked_at=NULL")
    r.run_once()
    assert dev(conn, a.mac)["category"] == "tv"
    # Back to "unknown": automatic classification may fill it again.
    dev_ops.update(conn, d["id"], {"category": "unknown"}, "user:t")
    conn.execute("UPDATE devices SET names_checked_at=NULL")
    r.run_once()
    assert (dev(conn, a.mac)["category"], dev(conn, a.mac)["category_source"]) == ("printer", "auto")


def test_identify_can_be_turned_off(cfg, conn):
    from dataclasses import replace
    cfg = replace(cfg, simulation=False)
    a = Host("192.168.1.31", "00:11:22:33:44:31", "Espressif Inc.")
    apply_scan(conn, [a], ts=1000)
    settings.update(conn, {"identify_enabled": False})
    Resolver(cfg, conn, lookup=lambda m, i: Found(services={"mdns": {"_ipp._tcp": None}}),
             leases=_NoLeases()).run_once()
    d = dev(conn, a.mac)
    assert d["category"] == "unknown" and d["category_source"] is None
    assert conn.execute("SELECT COUNT(*) FROM device_services").fetchone()[0] == 0


def test_services_are_kept_when_device_is_silent(conn):
    apply_scan(conn, [Host("192.168.1.32", "00:11:22:33:44:32", None)], ts=1000)
    assert store.save_services(conn, 1, "mdns", {"_ipp._tcp": "P"}, 1000)
    assert not store.save_services(conn, 1, "mdns", {}, 2000)
    assert not store.save_services(conn, 1, "mdns", {"_ipp._tcp": None}, 2000)   # name kept
    assert conn.execute("SELECT name FROM device_services").fetchone()[0] == "P"


class _NoLeases:
    configured = False
    error = None

    def names(self):
        return {}
