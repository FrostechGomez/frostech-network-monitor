"""Connection history: stretches opened and closed by scans, merges, the v7 backfill and the API."""

from fnm import connections, merge, settings
from fnm.arpscan import Host
from fnm.db import SCHEMA_VERSION, connect, init_db
from fnm.engine import apply_scan, prune

A = Host("192.168.1.10", "00:11:22:00:00:0a", None)
B = Host("192.168.1.11", "00:11:22:00:00:0b", None)


def rows(conn, mac):
    return [tuple(r) for r in conn.execute(
        "SELECT c.started_at, c.ended_at FROM connections c JOIN devices d ON d.id=c.device_id"
        " WHERE d.mac=? ORDER BY c.started_at", (mac,))]


def fast_offline(conn):
    settings.update(conn, {"offline_after_minutes": 1, "offline_missed_scans": 1})


def test_stretches_open_and_close_with_the_last_answer(conn):
    fast_offline(conn)
    apply_scan(conn, [A], ts=1000)                 # baseline: A appears
    apply_scan(conn, [A], ts=1300)
    assert rows(conn, A.mac) == [(1000, None)]
    apply_scan(conn, [], ts=1600)                  # A gone: closed at its last answer
    assert rows(conn, A.mac) == [(1000, 1300)]
    apply_scan(conn, [], ts=1900)                  # still gone: nothing new
    apply_scan(conn, [A], ts=2200)                 # back
    assert rows(conn, A.mac) == [(1000, 1300), (2200, None)]


def test_history_clips_to_the_window_and_counts_time(conn):
    fast_offline(conn)
    apply_scan(conn, [A], ts=1000)
    apply_scan(conn, [], ts=1600)
    apply_scan(conn, [A], ts=5000)
    apply_scan(conn, [A], ts=5600)
    dev_id = conn.execute("SELECT id FROM devices").fetchone()[0]
    h = connections.history(conn, dev_id, days=1, ts=5600)
    assert [(i["started_at"], i["ended_at"], i["open"]) for i in h["items"]] == [(5000, None, True), (1000, 1000, False)]
    assert h["online_seconds"] == 600 and h["count"] == 2
    h = connections.history(conn, dev_id, days=1, ts=5600 + 86400 - 2000)
    assert h["count"] == 1                         # the old stretch is outside the window
    assert connections.history(conn, 999) is None


def test_merge_keeps_both_histories(conn):
    fast_offline(conn)
    apply_scan(conn, [A], ts=1000)
    apply_scan(conn, [], ts=1600)                  # A offline at 1000
    apply_scan(conn, [B], ts=2000)                 # B: same phone, new private MAC
    a, b = [r[0] for r in conn.execute("SELECT id FROM devices ORDER BY id")]
    merge.merge(conn, a, b, "test", ts=2100)
    assert [tuple(r) for r in conn.execute("SELECT started_at, ended_at FROM connections WHERE device_id=?"
                                           " ORDER BY started_at", (a,))] == [(1000, 1000), (2000, None)]


def test_prune_drops_old_closed_stretches(conn):
    fast_offline(conn)
    apply_scan(conn, [A], ts=1000)
    apply_scan(conn, [], ts=1600)
    apply_scan(conn, [A], ts=2000)
    prune(conn, ts=1000 + 91 * 86400)
    assert rows(conn, A.mac) == [(2000, None)]


def test_v7_rebuilds_history_from_events(tmp_path):
    c = connect(tmp_path / "fnm.db")
    init_db(c)
    settings.update(c, {"offline_after_minutes": 1, "offline_missed_scans": 1})
    apply_scan(c, [A, B], ts=1000)
    apply_scan(c, [A], ts=1300)
    apply_scan(c, [A], ts=1600)                    # B offline (last seen 1000)
    apply_scan(c, [A, B], ts=1900)                 # B back
    apply_scan(c, [A], ts=2200)                    # B misses once
    apply_scan(c, [A], ts=2500)
    expected = {mac: rows(c, mac) for mac in (A.mac, B.mac)}
    # forget the table and migrate from v6 as an existing installation would
    c.execute("DROP TABLE connections")
    c.execute("UPDATE meta SET value='6' WHERE key='schema_version'")
    init_db(c)
    assert int(c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]) == SCHEMA_VERSION
    assert {mac: rows(c, mac) for mac in (A.mac, B.mac)} == expected
    assert expected[B.mac] == [(1000, 1000), (1900, 1900)]


def test_api_connections(cfg, monkeypatch):
    from fastapi.testclient import TestClient
    from fnm import security
    from fnm.web.app import create_app
    monkeypatch.setattr(security, "SCRYPT_N", 2 ** 12)
    with TestClient(create_app(cfg, start_background=False)) as c:
        code = cfg.setup_code_path.read_text().strip()
        r = c.post("/api/setup", json={"setup_code": code, "username": "frost", "password": "a-very-good-passphrase"})
        c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        conn = connect(cfg.db_path)
        apply_scan(conn, [A])
        dev_id = conn.execute("SELECT id FROM devices").fetchone()[0]
        body = c.get(f"/api/devices/{dev_id}/connections?days=7").json()
        assert body["count"] == 1 and body["items"][0]["open"] is True and body["days"] == 7
        assert c.get("/api/devices/999/connections").status_code == 404
        assert c.get(f"/api/devices/{dev_id}/connections?days=0").status_code == 422
