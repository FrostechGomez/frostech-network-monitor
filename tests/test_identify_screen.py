"""The «Identificar» screen: clues, guess confidence and the disconnect finder."""

import pytest
from fastapi.testclient import TestClient

from fnm import identify, security
from fnm.arpscan import Host
from fnm.db import connect
from fnm.engine import apply_scan
from fnm.names import store as names_store
from fnm.web.app import create_app

PRINTER = Host("192.168.1.20", "3c:52:82:00:00:01", "HP Inc.")
PHONE = Host("192.168.1.30", "da:a1:19:00:00:02", None)            # private MAC
PLUG = Host("192.168.1.40", "a4:cf:12:00:00:03", "Espressif Inc.")
MYSTERY = Host("192.168.1.50", "00:11:22:00:00:04", None)


def scan(conn, hosts, ts):
    """What the scanner does: a scan_runs row around apply_scan."""
    run = conn.execute("INSERT INTO scan_runs(started_at, status, trigger) VALUES (?, 'running', 'manual')",
                       (ts,)).lastrowid
    apply_scan(conn, hosts, ts=ts + 2)
    conn.execute("UPDATE scan_runs SET status='ok', finished_at=? WHERE id=?", (ts + 2, run))


def dev(conn, mac):
    return conn.execute("SELECT * FROM devices WHERE mac=?", (mac,)).fetchone()


def by_mac(items, mac):
    return next(d for d in items if d["mac"] == mac)


@pytest.fixture
def network(conn):
    scan(conn, [PRINTER, PHONE, PLUG, MYSTERY], 1000)
    p = dev(conn, PRINTER.mac)["id"]
    names_store.save_services(conn, p, "mdns", {"_ipp._tcp": None}, 1000)
    names_store.save(conn, dev(conn, PHONE.mac)["id"], {"dhcp": "iPhone"}, 1000)
    conn.execute("UPDATE devices SET os='Apple' WHERE mac=?", (PHONE.mac,))
    return conn


def test_guess_confidence_follows_the_evidence(network):
    items = identify.pending(network)
    printer = by_mac(items, PRINTER.mac)["guess"]
    assert (printer["category"], printer["kind"], printer["confidence"]) == ("printer", "mdns", "high")
    phone = by_mac(items, PHONE.mac)["guess"]
    assert (phone["category"], phone["confidence"], phone["brand"]) == ("phone", "medium", "Apple")
    plug = by_mac(items, PLUG.mac)["guess"]
    assert (plug["category"], plug["kind"], plug["confidence"]) == ("iot", "vendor", "medium")
    assert by_mac(items, MYSTERY.mac)["guess"]["confidence"] == "none"
    # the surest first
    assert [d["guess"]["confidence"] for d in items][0] == "high"
    assert items[-1]["mac"] == MYSTERY.mac


def test_specific_names_are_confident_and_private_macs_are_a_hint(network):
    names_store.save(network, dev(network, PHONE.mac)["id"], {"mdns": "iPhone-de-Ana"}, 1001)
    names_store.refresh_best(network, dev(network, PHONE.mac)["id"], 1001)
    g = identify.guess(network, dev(network, PHONE.mac))
    assert g["confidence"] == "high" and g["value"] == "iPhone-de-Ana"
    network.execute("DELETE FROM device_names"); network.execute("UPDATE devices SET hostname=NULL, os=NULL")
    g = identify.guess(network, dev(network, PHONE.mac))
    assert (g["category"], g["kind"], g["confidence"]) == (None, "private_mac", "low")


def test_a_category_you_chose_is_trusted(network):
    network.execute("UPDATE devices SET category='tv', category_source='user' WHERE mac=?", (MYSTERY.mac,))
    g = identify.guess(network, dev(network, MYSTERY.mac))
    assert (g["category"], g["kind"], g["confidence"]) == ("tv", "user", "high")


def test_clues_list_everything_known(network):
    network.execute("UPDATE devices SET web_title='HP LaserJet M404', web_port=80, model='LaserJet M404'"
                    " WHERE mac=?", (PRINTER.mac,))
    kinds = [c["kind"] for c in identify.clues(network, dev(network, PRINTER.mac))]
    assert kinds == ["model", "web", "service", "vendor"]
    phone = identify.clues(network, dev(network, PHONE.mac))
    assert {"kind": "name", "source": "dhcp", "value": "iPhone"} in phone
    assert {"kind": "os", "value": "Apple"} in phone and {"kind": "private_mac", "value": None} in phone


def test_approved_devices_leave_the_list(network):
    network.execute("UPDATE devices SET trust='approved' WHERE mac=?", (PRINTER.mac,))
    assert PRINTER.mac not in [d["mac"] for d in identify.pending(network)]


# --------------------------------------------------------------------------- disconnect finder
def test_unplugged_device_shows_up_as_gone(network):
    state = identify.start_watch(network, "frost", ts=1100)
    assert state["active"] and state["watched"] == 4 and state["scans"] == 0
    # first scan after starting: the plug was still on
    scan(network, [PRINTER, PHONE, PLUG, MYSTERY], 1110)
    assert identify.watch_status(network, 1115)["gone"] == []
    # unplugged; the phone dozes through one scan
    scan(network, [PRINTER, MYSTERY], 1120)
    scan(network, [PRINTER, PHONE, MYSTERY], 1130)
    st = identify.watch_status(network, 1135)
    assert st["scans"] == 3
    assert [(d["mac"], d["missed"]) for d in st["gone"]] == [(PLUG.mac, 2)]


def test_plugged_in_device_shows_up_as_appeared(network):
    identify.start_watch(network, "frost", ts=1100)
    new = Host("192.168.1.60", "00:aa:bb:00:00:05", None)
    scan(network, [PRINTER, PHONE, PLUG, MYSTERY, new], 1110)
    st = identify.watch_status(network, 1115)
    assert [d["mac"] for d in st["appeared"]] == [new.mac] and st["gone"] == []


def test_watch_needs_a_scan_and_expires(conn):
    with pytest.raises(LookupError):
        identify.start_watch(conn, "frost", ts=1000)
    scan(conn, [PRINTER], 1000)
    identify.start_watch(conn, "frost", ts=1000)
    assert identify.watch_status(conn, 1000 + identify.WATCH_TTL + 1) == {"active": False, "expired": True}
    assert identify.watch_status(conn, 1000 + identify.WATCH_TTL + 2) == {"active": False}


# --------------------------------------------------------------------------- API
@pytest.fixture
def client(cfg, monkeypatch):
    monkeypatch.setattr(security, "SCRYPT_N", 2 ** 12)
    app = create_app(cfg, start_background=False)
    with TestClient(app) as c:
        code = cfg.setup_code_path.read_text().strip()
        r = c.post("/api/setup", json={"setup_code": code, "username": "frost",
                                       "password": "a-very-good-passphrase"})
        c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        yield c


def test_api_identify_and_finder(client, cfg):
    assert client.get("/api/identify").json() == {"items": []}
    assert client.post("/api/identify/watch").status_code == 409          # no scan yet
    assert client.post("/api/identify/watch/scan").status_code == 409     # no watch
    conn = connect(cfg.db_path)
    scan(conn, [PRINTER, PLUG], 1000)
    items = client.get("/api/identify").json()["items"]
    assert {d["mac"] for d in items} == {PRINTER.mac, PLUG.mac} and "clues" in items[0]
    r = client.post("/api/identify/watch")
    assert r.status_code == 200 and r.json()["watched"] == 2
    assert client.post("/api/identify/watch/scan").json() == {"queued": True}
    assert client.post("/api/identify/watch/scan").json() == {"queued": False}   # one at a time
    assert client.get("/api/identify/watch").json()["active"] is True
    assert client.delete("/api/identify/watch").status_code == 200
    assert client.get("/api/identify/watch").json() == {"active": False}


# --------------------------------------------------------------------------- new-device alert
def test_alert_says_what_it_probably_is_and_why():
    from fnm.notify.messages import render
    ev = {"type": "device_new", "data": {},
          "guess": {"category": "printer", "kind": "mdns", "value": "_ipp._tcp", "brand": "HP Inc.",
                    "confidence": "high"}}
    dev = {"name": None, "hostname": "HP3C52A1", "ip": "192.168.1.20", "mac": "3c:52:82:00:00:01",
           "vendor": "HP Inc.", "trust": "pending"}
    _, rows = render(ev, dev, "es")
    assert rows[:3] == [("Nombre", "HP3C52A1"), ("Probablemente", "impresora (casi seguro)"),
                        ("Por qué", "porque anuncia IPP")]
    _, rows = render({**ev, "guess": {"category": "camera", "kind": "web", "value": "WEB SERVICE",
                                      "brand": None, "confidence": "high"}}, dev, "en")
    assert ("Probably", "camera (almost certain)") in rows and ("Why", "from its web page “WEB SERVICE”") in rows


def test_alert_without_a_guess_points_to_the_finder():
    from fnm.notify.messages import render
    dev = {"ip": "192.168.1.30", "mac": "da:a1:19:00:00:02", "trust": "pending", "is_random_mac": 1}
    _, rows = render({"type": "device_new", "data": {}, "guess": {"category": None, "kind": "private_mac",
                                                                   "confidence": "low"}}, dev, "es")
    assert ("Probablemente", "un móvil, tableta u ordenador (usa MAC privada)") in rows
    assert any("Buscar desconectando" in v for _, v in rows)
    # other events are unchanged
    _, rows = render({"type": "device_offline", "data": {}, "guess": {"category": "tv"}}, dev, "es")
    assert not any(label == "Probablemente" for label, _ in rows)


def test_dispatcher_waits_for_the_lookup_and_sends_the_guess(cfg, conn, monkeypatch):
    from fnm import settings
    from fnm.notify import dispatcher
    from fnm.secrets_store import SecretStore
    secrets = SecretStore(cfg.data_dir / "secrets.json")
    secrets.set("telegram_bot_token", "123:abc")
    settings.update(conn, {"telegram_enabled": True, "telegram_allowed_chat_ids": [42]})
    n = dispatcher.Notifier(lambda: conn, secrets)
    sent = []
    monkeypatch.setattr(n, "send_telegram", lambda c, text, buttons=None: sent.append(text))
    import time
    t0 = int(time.time())
    apply_scan(conn, [MYSTERY], ts=t0)                      # baseline
    apply_scan(conn, [MYSTERY, PRINTER], ts=t0)             # new printer
    n.process_once()
    assert len(sent) == 1                                   # only the baseline: the printer waits
    p = dev(conn, PRINTER.mac)["id"]
    names_store.save_services(conn, p, "mdns", {"_ipp._tcp": None}, t0)
    names_store.mark_checked(conn, [p], t0 + 1)
    n.process_once()
    assert len(sent) == 2 and "impresora" in sent[1] and "porque anuncia IPP" in sent[1]
