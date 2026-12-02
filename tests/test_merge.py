"""0.4 · duplicate devices (private MACs): suggestions, merge, scanner, notifications."""

import pytest

from fnm import changes, settings
from fnm import devices as dev_ops
from fnm import merge
from fnm.arpscan import Host
from fnm.db import connect, init_db
from fnm.engine import apply_scan
from fnm.names import store
from fnm.notify import dispatcher
from fnm.secrets_store import SecretStore

ROUTER = Host("192.168.1.1", "00:11:22:33:44:01", "Router Co")
OLD = Host("192.168.1.50", "da:11:22:33:44:50", None)     # phone, private MAC #1
NEW = Host("192.168.1.51", "de:11:22:33:44:51", None)     # same phone, private MAC #2
TOKEN = "123456789:" + "B" * 35


def did(conn, mac):
    return conn.execute("SELECT id FROM devices WHERE mac=?", (mac,)).fetchone()[0]


def setup_rotation(conn):
    """The phone is seen with OLD, goes away, comes back with NEW. Both report the same name."""
    apply_scan(conn, [ROUTER, OLD], ts=1000)                       # baseline
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1})
    apply_scan(conn, [ROUTER], ts=2000)
    apply_scan(conn, [ROUTER, NEW], ts=3000)
    old, new = did(conn, OLD.mac), did(conn, NEW.mac)
    for i in (old, new):
        store.save(conn, i, {"dhcp": "Anas-Phone"}, 3000)
    return old, new


def test_suggest_same_name_never_together(conn):
    old, new = setup_rotation(conn)
    s = merge.suggest(conn, new)
    assert [c["id"] for c in s] == [old]
    assert (s[0]["into"], s[0]["source"]) == (old, new)          # keep the older one
    assert merge.suggest(conn, old)[0]["into"] == old


def test_no_suggestion_when_seen_together_or_generic(conn):
    old, new = setup_rotation(conn)
    apply_scan(conn, [ROUTER, OLD, NEW], ts=4000)                 # both answer: two phones
    assert merge.suggest(conn, new) == []
    store.save(conn, new, {"dhcp": "iPhone"}, 5000)
    store.save(conn, old, {"dhcp": "iPhone"}, 5000)
    assert merge.suggest(conn, new) == []


def test_no_suggestion_for_two_fixed_macs(conn):
    a, b = Host("192.168.1.60", "00:11:22:33:44:60", None), Host("192.168.1.61", "00:11:22:33:44:61", None)
    apply_scan(conn, [a], ts=1000)
    apply_scan(conn, [b], ts=5000)
    for h in (a, b):
        store.save(conn, did(conn, h.mac), {"mdns": "same"}, 5000)
    assert merge.suggest(conn, did(conn, b.mac)) == []


def test_merge_moves_history_and_keeps_target(conn):
    old, new = setup_rotation(conn)
    dev_ops.update(conn, old, {"name": "Teléfono de Ana", "category": "phone"}, "user:t")
    dev_ops.set_trust(conn, old, "approved", "user:t")
    merged = merge.merge(conn, old, new, "user:t", ts=3100)
    assert merged["name"] == "Teléfono de Ana" and merged["trust"] == "approved"
    assert merged["ip"] == NEW.ip and merged["presence"] == "online"
    assert merged["first_seen"] == 1000 and merged["last_seen"] == 3000
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE id=?", (new,)).fetchone()[0] == 0
    ips = {r[0] for r in conn.execute("SELECT ip FROM ip_history WHERE device_id=?", (old,))}
    assert ips == {OLD.ip, NEW.ip}
    assert merge.other_macs(conn, old)[0]["mac"] == NEW.mac
    ev = conn.execute("SELECT type, data FROM events WHERE device_id=? ORDER BY id DESC LIMIT 1",
                      (old,)).fetchone()
    assert ev["type"] == "device_merged" and NEW.mac in ev["data"]
    # The new-device alert of the source is moot now.
    assert conn.execute("SELECT notified FROM events WHERE type='device_new'").fetchone()[0] == 2
    with pytest.raises(merge.MergeError):
        merge.merge(conn, old, old, "user:t")
    with pytest.raises(merge.MergeError):
        merge.merge(conn, old, new, "user:t")                    # already gone


def test_scanner_matches_merged_mac(conn):
    old, new = setup_rotation(conn)
    merge.merge(conn, old, new, "user:t", ts=3100)
    stats = apply_scan(conn, [ROUTER, NEW], ts=4000)
    assert stats.new == 0
    assert conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 2
    assert conn.execute("SELECT last_seen FROM device_macs WHERE mac=?", (NEW.mac,)).fetchone()[0] == 4000
    # Answering with both MACs in one scan still counts as one device, no IP flapping.
    stats = apply_scan(conn, [ROUTER, OLD, NEW], ts=5000)
    assert stats.new == 0 and stats.ip_changes == 1


def test_merged_device_is_not_listed_as_new(conn):
    old, new = setup_rotation(conn)
    assert changes.since_last_visit(conn, 1500, ts=3200)["new"]["count"] == 1
    merge.merge(conn, old, new, "user:t", ts=3100)
    assert changes.since_last_visit(conn, 1500, ts=3200)["new"]["count"] == 0


# ---------------------------------------------------------------- notifications
def make_notifier(cfg, conn):
    secrets = SecretStore(cfg.secrets_path)
    secrets.set("telegram_bot_token", TOKEN)
    settings.update(conn, {"telegram_enabled": True, "telegram_allowed_chat_ids": [42]})
    return dispatcher.Notifier(lambda: conn, secrets)


def test_private_mac_alert_waits_for_names_then_says_possibly(cfg, conn, monkeypatch):
    n = make_notifier(cfg, conn)
    sent = []
    monkeypatch.setattr(n, "send_telegram", lambda c, text, buttons=None: sent.append((text, buttons)))
    apply_scan(conn, [ROUTER, OLD], ts=1000)
    store.save(conn, did(conn, OLD.mac), {"dhcp": "Anas-Phone"}, 1000)
    conn.execute("UPDATE events SET notified=2")
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1})
    apply_scan(conn, [ROUTER], ts=2000)
    conn.execute("UPDATE events SET notified=2")
    t0 = dispatcher.now()
    apply_scan(conn, [ROUTER, NEW], ts=t0)
    n.process_once()
    assert sent == []                                            # held: fnm-names has not looked yet
    new = did(conn, NEW.mac)
    store.save(conn, new, {"dhcp": "Anas-Phone"}, t0)
    store.mark_checked(conn, [new], t0 + 1)
    n.process_once()
    assert len(sent) == 1
    text, buttons = sent[0]
    assert "Anas-Phone" in text and buttons[0][0]["callback_data"] == f"fnm:m:{new}:{did(conn, OLD.mac)}"


def test_hold_expires(cfg, conn):
    ev = {"type": "device_new", "ts": 1000}
    d = {"is_random_mac": 1, "names_checked_at": None}
    assert dispatcher.hold_new_device(ev, d, 1050)
    assert not dispatcher.hold_new_device(ev, d, 1000 + dispatcher.HOLD_RANDOM_MAC)
    assert not dispatcher.hold_new_device(ev, {**d, "names_checked_at": 1001}, 1050)
    # every new device waits for the lookup, so the alert can say what it is...
    assert dispatcher.hold_new_device(ev, {**d, "is_random_mac": 0}, 1050)
    # ...unless name lookups are off: then only private MACs wait
    assert not dispatcher.hold_new_device(ev, {**d, "is_random_mac": 0}, 1050, names_enabled=False)
    assert dispatcher.hold_new_device(ev, d, 1050, names_enabled=False)


def test_auto_merge_when_enabled(cfg, conn, monkeypatch):
    n = make_notifier(cfg, conn)
    sent = []
    monkeypatch.setattr(n, "send_telegram", lambda c, text, buttons=None: sent.append(text))
    apply_scan(conn, [ROUTER, OLD], ts=1000)
    old = did(conn, OLD.mac)
    store.save(conn, old, {"dhcp": "Anas-Phone"}, 1000)
    conn.execute("UPDATE events SET notified=2")
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1, "merge_auto": True})
    apply_scan(conn, [ROUTER], ts=2000)
    conn.execute("UPDATE events SET notified=2")
    t0 = dispatcher.now()
    apply_scan(conn, [ROUTER, NEW], ts=t0)
    new = did(conn, NEW.mac)
    store.save(conn, new, {"dhcp": "Anas-Phone"}, t0)
    store.mark_checked(conn, [new], t0)
    n.process_once()
    assert sent == []
    assert conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 2
    assert merge.other_macs(conn, old)[0]["mac"] == NEW.mac


def test_telegram_merge_button(cfg, conn):
    from tests.test_notify import FakeClient
    n = make_notifier(cfg, conn)
    old, new = setup_rotation(conn)
    client = FakeClient()
    upd = {"callback_query": {"id": "x", "from": {"id": 42}, "data": f"fnm:m:{new}:{old}",
                              "message": {"chat": {"id": 42}, "message_id": 5}}}
    n.handle_update(client, upd)
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE id=?", (new,)).fetchone()[0] == 0
    answer = [p for m, p in client.calls if m == "answerCallbackQuery"][-1]
    assert "Anas-Phone" in answer["text"]
    n.handle_update(client, upd)                                 # pressed twice
    assert "No se pudo" in [p for m, p in client.calls if m == "answerCallbackQuery"][-1]["text"]
    bad = {"callback_query": {**upd["callback_query"], "data": f"fnm:a:{old}:{new}"}}
    n.handle_update(client, bad)                                 # 4 parts only for merge
    assert conn.execute("SELECT trust FROM devices WHERE id=?", (old,)).fetchone()[0] == "pending"


@pytest.fixture
def client(cfg):
    from fastapi.testclient import TestClient

    from fnm.web.app import create_app
    from tests.test_api import do_setup
    with TestClient(create_app(cfg, start_background=False)) as c:
        do_setup(c, cfg)
        yield c


def test_merge_api(client, cfg):
    conn = connect(cfg.db_path)
    init_db(conn)
    old, new = setup_rotation(conn)
    d = client.get(f"/api/devices/{new}").json()
    assert d["duplicates"][0]["id"] == old and d["macs"] == []
    assert client.get("/api/duplicates").json()["items"][0]["device_id"] in (old, new)
    assert client.post(f"/api/devices/{old}/merge", json={"source_id": old}).status_code == 422
    r = client.post(f"/api/devices/{old}/merge", json={"source_id": new})
    assert r.status_code == 200 and r.json()["id"] == old
    assert client.get(f"/api/devices/{new}").status_code == 404
    assert client.get(f"/api/devices/{old}").json()["macs"][0]["mac"] == NEW.mac
    assert client.get("/api/devices", params={"q": "de:11"}).json()["total"] == 1
    assert client.post(f"/api/devices/{old}/merge", json={"source_id": new}).status_code == 404
