"""Router client lists: parsers, the HTTP flows (fake servers), storage and the poller."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fnm import router, settings
from fnm.arpscan import Host
from fnm.engine import apply_scan
from fnm.router import Conn, RouterClient, RouterError, fritzbox, mikrotik, openwrt, store, unifi
from fnm.router.poller import RouterPoller
from fnm.secrets_store import SecretStore

MAC_A, MAC_B = "aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02"


# --------------------------------------------------------------------------- parsers
def test_openwrt_parse_merges_leases_and_hints():
    leases = {"dhcp_leases": [{"hostname": "printer", "macaddr": "AA:BB:CC:00:00:01", "ipaddr": "192.168.1.20"}]}
    hints = {"AA:BB:CC:00:00:01": {"name": "ignored", "ipaddrs": ["192.168.1.20"]},
             "AA:BB:CC:00:00:02": {"name": "static-nas", "ipaddrs": ["192.168.1.5"]}}
    got = {c.mac: c for c in openwrt.parse(leases, hints)}
    assert got[MAC_A].hostname == "printer" and got[MAC_A].active
    assert got[MAC_B].hostname == "static-nas" and got[MAC_B].ip == "192.168.1.5"


def test_mikrotik_parse_uses_the_comment_as_label():
    leases = [{"mac-address": "AA:BB:CC:00:00:01", "address": "192.168.88.10", "host-name": "esp-1a2b",
               "comment": "Enchufe calentador", "status": "bound"},
              {"mac-address": "", "address": "192.168.88.11"}]
    [c] = mikrotik.parse(leases)
    assert (c.mac, c.label, c.hostname, c.name, c.active) == (MAC_A, "Enchufe calentador", "esp-1a2b",
                                                              "Enchufe calentador", True)
    with pytest.raises(RouterError):
        mikrotik.parse({"error": 401})


def test_fritzbox_parse_host_list():
    xml = b"""<?xml version="1.0"?><List>
      <Item><Index>1</Index><IPAddress>192.168.178.20</IPAddress><MACAddress>AA:BB:CC:00:00:01</MACAddress>
        <Active>1</Active><HostName>Tele-Salon</HostName><InterfaceType>802.11</InterfaceType></Item>
      <Item><MACAddress>AA:BB:CC:00:00:02</MACAddress><Active>0</Active><HostName>NAS</HostName>
        <InterfaceType>Ethernet</InterfaceType></Item></List>"""
    got = {c.mac: c for c in fritzbox.parse(xml)}
    assert got[MAC_A].label == "Tele-Salon" and got[MAC_A].interface == "wifi" and got[MAC_A].active
    assert got[MAC_B].interface == "wired" and got[MAC_B].active is False
    with pytest.raises(RouterError):
        fritzbox.parse(b"<not xml")


def test_unifi_parse_clients():
    payload = {"meta": {"rc": "ok"}, "data": [
        {"mac": "aa:bb:cc:00:00:01", "ip": "10.0.0.5", "hostname": "Galaxy-S24", "name": "Móvil de Ana",
         "is_wired": False, "essid": "Casa"},
        {"mac": "aa:bb:cc:00:00:02", "last_ip": "10.0.0.6", "is_wired": True}]}
    got = {c.mac: c for c in unifi.parse(payload)}
    assert got[MAC_A].name == "Móvil de Ana" and got[MAC_A].ssid == "Casa" and got[MAC_A].interface == "wifi"
    assert got[MAC_B].ip == "10.0.0.6" and got[MAC_B].interface == "wired" and got[MAC_B].name is None


def test_only_local_routers():
    with pytest.raises(RouterError):
        router.check_host("8.8.8.8")
    with pytest.raises(RouterError):
        router.check_host("")
    assert router.check_host("192.168.1.1") == "192.168.1.1"


def test_fetch_keeps_one_entry_per_mac(monkeypatch):
    monkeypatch.setattr(openwrt, "fetch", lambda c: [RouterClient(MAC_A, hostname="x"),
                                                     RouterClient(MAC_A, label="Tele")])
    [c] = router.fetch(Conn("openwrt", "192.168.1.1"))
    assert c.label == "Tele"


# --------------------------------------------------------------------------- HTTP flows
class FakeRouter(BaseHTTPRequestHandler):
    calls: list = []

    def _send(self, status, body, headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        FakeRouter.calls.append((self.path, body))
        if self.path == "/ubus":
            sid, obj, method, args = body["params"]
            if (obj, method) == ("session", "login"):
                ok = args["password"] == "pw"
                return self._send(200, {"jsonrpc": "2.0", "id": 1,
                                        "result": [0, {"ubus_rpc_session": "S1"}] if ok else [6]})
            if sid != "S1":
                return self._send(200, {"jsonrpc": "2.0", "id": 1, "result": [6]})
            if method == "getDHCPLeases":
                return self._send(200, {"jsonrpc": "2.0", "id": 1, "result": [0, {"dhcp_leases": [
                    {"hostname": "printer", "macaddr": "AA:BB:CC:00:00:01", "ipaddr": "192.168.1.20"}]}]})
            return self._send(200, {"jsonrpc": "2.0", "id": 1, "result": [0, {}]})
        if self.path == "/api/login":                                   # classic UniFi
            return self._send(200, {"meta": {"rc": "ok"}}, {"Set-Cookie": "unifises=abc; Path=/"})
        self._send(404, {})

    def do_GET(self):  # noqa: N802
        FakeRouter.calls.append((self.path, self.headers.get("Cookie")))
        if self.path == "/api/s/default/stat/sta":
            if self.headers.get("Cookie") != "unifises=abc":
                return self._send(401, {})
            return self._send(200, {"data": [{"mac": "aa:bb:cc:00:00:02", "name": "NAS"}]})
        self._send(404, {})

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def fake():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeRouter)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def test_openwrt_flow(fake):
    [c] = openwrt.fetch(Conn("openwrt", "127.0.0.1", "root", "pw", port=fake))
    assert c.hostname == "printer"
    with pytest.raises(RouterError, match="rejected"):
        openwrt.fetch(Conn("openwrt", "127.0.0.1", "root", "bad", port=fake))


def test_unifi_classic_flow_keeps_the_session_cookie(fake, monkeypatch):
    # the classic controller listens on 8443; point the fake at it through the URL builder
    monkeypatch.setattr(unifi, "fetch", unifi.fetch)
    s = unifi.Session(5)
    s.request("POST", f"http://127.0.0.1:{fake}/api/login", json={})
    assert unifi.parse(s.json("GET", f"http://127.0.0.1:{fake}/api/s/default/stat/sta"))[0].name == "NAS"


def test_unreachable_router_is_a_router_error():
    with pytest.raises(RouterError, match="cannot reach"):
        openwrt.fetch(Conn("openwrt", "127.0.0.1", "root", "pw", port=1, timeout=0.5))


# --------------------------------------------------------------------------- store and poller
def test_store_names_devices_and_keeps_labels_first(conn):
    apply_scan(conn, [Host("192.168.1.20", MAC_A, "HP Inc."), Host("192.168.1.5", MAC_B, None)], ts=1000)
    conn.execute("INSERT INTO device_names(device_id, source, name, first_seen, last_seen)"
                 " SELECT id, 'mdns', 'HP3C52A1', 1000, 1000 FROM devices WHERE mac=?", (MAC_A,))
    assert store.record(conn, [RouterClient(MAC_A, hostname="HP3C52A1", label="Impresora oficina",
                                            interface="wired")], 1100) == 1
    assert store.record(conn, [RouterClient(MAC_A, hostname="HP3C52A1", label="Impresora oficina",
                                            interface="wired")], 1200) == 0
    assert store.apply(conn, 1200) == 1
    d = conn.execute("SELECT id, hostname, hostname_source, category FROM devices WHERE mac=?", (MAC_A,)).fetchone()
    assert (d["hostname"], d["hostname_source"], d["category"]) == ("Impresora oficina", "router", "printer")
    assert store.for_device(conn, d["id"])["interface"] == "wired"


def test_poller_reads_stores_and_reports(cfg, conn):
    apply_scan(conn, [Host("192.168.1.20", MAC_A, None)], ts=1000)
    secrets = SecretStore(cfg.data_dir / "secrets.json")
    p = RouterPoller(lambda: conn, secrets, fetcher=lambda c: [RouterClient(MAC_A, label="Tele salón")])
    assert p.poll_once() == 0 and p.status()["state"] == "disabled"
    settings.update(conn, {"router_enabled": True, "router_host": "192.168.1.1"})
    assert p.poll_once() == 1
    assert p.status()["state"] == "ok" and p.status()["clients"] == 1
    assert conn.execute("SELECT hostname FROM devices").fetchone()[0] == "Tele salón"
    assert p.test() == {"clients": 1, "labelled": 1, "sample": ["Tele salón"]}


def test_poller_passes_saved_settings_and_password(cfg, conn):
    secrets = SecretStore(cfg.data_dir / "secrets.json")
    secrets.set("router_password", "s3cret")
    settings.update(conn, {"router_enabled": True, "router_kind": "mikrotik", "router_host": "192.168.88.1",
                           "router_username": "fnm", "router_port": 8443})
    seen = []
    p = RouterPoller(lambda: conn, secrets, fetcher=lambda c: seen.append(c) or [])
    p.poll_once()
    assert (seen[0].kind, seen[0].host, seen[0].port, seen[0].username, seen[0].password) == \
        ("mikrotik", "192.168.88.1", 8443, "fnm", "s3cret")


def test_simulated_router_labels_sim_devices(cfg, conn):
    from fnm import simulator
    apply_scan(conn, simulator.scan(0).hosts, ts=1000)
    settings.update(conn, {"router_enabled": True})
    p = RouterPoller(lambda: conn, SecretStore(cfg.data_dir / "s.json"), simulation=True)
    assert p.poll_once() >= 1
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE hostname_source='router'").fetchone()[0] >= 1
