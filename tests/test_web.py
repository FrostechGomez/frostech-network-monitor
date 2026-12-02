"""Reading a device's admin page: title/realm parsing, redirects, limits, classification."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fnm.classify import Evidence, classify
from fnm.names import web

PAGES = {
    "/": (200, {"Content-Type": "text/html; charset=utf-8", "Server": "lighttpd/1.4"},
          b"<html><head><TITLE>\n  TP-Link &amp; Archer C6  </TITLE></head></html>"),
    "/latin": (200, {"Content-Type": "text/html; charset=iso-8859-1"},
               "<title>Cámara IP</title>".encode("latin-1")),
    "/to-login": (302, {"Location": "/login.html"}, b""),
    "/login.html": (200, {}, b"<title>HP LaserJet M404dn</title>"),
    "/away": (302, {"Location": "http://203.0.113.9/evil"}, b""),
    "/loop": (302, {"Location": "/loop"}, b""),
    "/auth": (401, {"WWW-Authenticate": 'Basic realm="NETGEAR GS308E"'}, b""),
    "/generic": (200, {}, b"<title>Login</title>"),
    "/big": (200, {}, b"<title>" + b"A" * 200 + b"</title>" + b"x" * (200 * 1024)),
    "/ctrl": (200, {}, b"<title>Cam\x00era\x1b[31m</title>"),
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        status, headers, body = PAGES.get(self.path, (404, {}, b""))
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def get(port, path, monkeypatch=None):
    orig = web._request
    if path != "/":
        def first(ip, p, tls, pth, timeout, _done=[False]):
            if not _done[0]:
                _done[0] = True
                pth = path
            return orig(ip, p, tls, pth, timeout)
        web._request = first
    try:
        return web.probe("127.0.0.1", port, False, timeout=2)
    finally:
        web._request = orig


def test_title_and_server(server):
    info = get(server, "/")
    assert info.title == "TP-Link & Archer C6" and info.server == "lighttpd/1.4" and info.port == server


def test_charset_from_header(server):
    assert get(server, "/latin").title == "Cámara IP"


def test_follows_one_redirect_on_the_same_device(server):
    assert get(server, "/to-login").title == "HP LaserJet M404dn"


def test_never_follows_a_redirect_elsewhere_or_loops(server):
    assert not get(server, "/away").found
    assert not get(server, "/loop").found


def test_login_realm(server):
    info = get(server, "/auth")
    assert info.realm == "NETGEAR GS308E" and info.summary() == "NETGEAR GS308E"


def test_generic_titles_are_dropped(server):
    assert get(server, "/generic").title is None


def test_long_and_hostile_pages_are_bounded(server):
    assert len(get(server, "/big").title) <= web.MAX_TEXT
    assert get(server, "/ctrl").title == "Cam era [31m"


def test_closed_port_gives_nothing():
    assert web.probe("127.0.0.1", 1, False, timeout=0.5) is None


@pytest.mark.parametrize("loc,expected", [
    ("/login", (80, False, "/login")),
    ("login.html", (80, False, "/login.html")),
    ("https://192.168.1.1/", (443, True, "/")),
    ("https://192.168.1.1:8443/x?y=1", (8443, True, "/x?y=1")),
    ("http://192.168.1.2/", None),
    ("javascript:alert(1)", None),
])
def test_redirect_rules(loc, expected):
    assert web._same_host_redirect("192.168.1.1", 80, False, loc) == expected


@pytest.mark.parametrize("text,cat", [
    ("TP-Link Archer C6", "router"),
    ("HP LaserJet M404dn", "printer"),
    ("Synology DiskStation", "nas"),
    ("NETGEAR GS308E · managed switch", "switch"),
    ("Hikvision · webs", "camera"),
    ("Home Assistant", "server"),
    ("Tasmota", "smart_home"),
    ("WEB SERVICE", "camera"),          # Dahua cameras, seen on a real network
])
def test_web_rules(text, cat):
    g = classify(Evidence(web=text))
    assert g.category == cat and g.reason.startswith("web:")


def test_web_ranks_below_services_and_above_vendor():
    assert classify(Evidence(web="Router", services=["_ipp._tcp"])).category == "printer"
    assert classify(Evidence(web="HP LaserJet", vendor="Espressif Inc.")).category == "printer"


def test_simulated_lookup_reads_admin_pages(cfg, conn):
    from fnm import engine
    from fnm.arpscan import Host
    from fnm.names.resolver import Resolver, simulated_lookup
    engine.apply_scan(conn, [Host("192.0.2.17", "00:00:5e:00:53:17", "[SIM] IP Camera Co")], ts=1000)
    Resolver(cfg, conn, lookup=simulated_lookup(set(), identify=True)).run_once()
    d = conn.execute("SELECT web_title, web_port, category FROM devices").fetchone()
    assert d[:] == ("[SIM] Network Camera Web Service", 80, "camera")
