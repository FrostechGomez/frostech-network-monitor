from fnm import engine, settings
from fnm.arpscan import Host

A = Host("192.168.1.10", "00:11:22:33:44:01", "Vendor A")
B = Host("192.168.1.11", "00:11:22:33:44:02", "Vendor B")
C = Host("192.168.1.12", "da:11:22:33:44:03", None)


def events(conn, type_=None):
    sql = "SELECT * FROM events" + (" WHERE type=?" if type_ else "")
    return [dict(r) for r in conn.execute(sql, (type_,) if type_ else ())]


def test_first_scan_is_silent_baseline(conn):
    st = engine.apply_scan(conn, [A, B], ts=1000)
    assert st.baseline and st.new == 2
    assert not events(conn, "device_new")
    base = events(conn, "baseline_completed")
    assert len(base) == 1 and base[0]["notified"] == 0
    assert all(e["notified"] == engine.SILENT for e in events(conn, "baseline_device"))
    assert settings.get(conn, "baseline_done") is True


def test_new_device_after_baseline(conn):
    engine.apply_scan(conn, [A], ts=1000)
    engine.apply_scan(conn, [A, C], ts=1300)
    new = events(conn, "device_new")
    assert len(new) == 1
    dev = conn.execute("SELECT * FROM devices WHERE mac=?", (C.mac,)).fetchone()
    assert dev["trust"] == "pending" and dev["is_random_mac"] == 1


def test_ip_change_recorded(conn):
    engine.apply_scan(conn, [A], ts=1000)
    engine.apply_scan(conn, [Host("192.168.1.99", A.mac, A.vendor)], ts=1300)
    ev = events(conn, "ip_changed")
    assert len(ev) == 1
    hist = conn.execute("SELECT ip FROM ip_history ORDER BY first_seen").fetchall()
    assert [h[0] for h in hist] == ["192.168.1.10", "192.168.1.99"]


def test_offline_requires_missed_scans_and_time(conn):
    # defaults: 2 missed scans and 15 minutes
    engine.apply_scan(conn, [A, B], ts=0)
    engine.apply_scan(conn, [A], ts=300)      # 1 miss, 5 min
    assert not events(conn, "device_offline")
    engine.apply_scan(conn, [A], ts=600)      # 2 misses, 10 min -> still online
    assert not events(conn, "device_offline")
    engine.apply_scan(conn, [A], ts=900)      # 3 misses, 15 min -> offline
    assert len(events(conn, "device_offline")) == 1
    engine.apply_scan(conn, [A], ts=1200)     # no duplicate offline event
    assert len(events(conn, "device_offline")) == 1
    engine.apply_scan(conn, [A, B], ts=1500)
    assert len(events(conn, "device_returned")) == 1


def test_flapping_device_is_silenced(conn):
    settings.update(conn, {"offline_after_minutes": 1, "offline_missed_scans": 1,
                           "notify_cooldown_minutes": 0, "flap_threshold": 4,
                           "flap_window_minutes": 60})
    engine.apply_scan(conn, [A, B], ts=0)
    ts = 0
    for i in range(6):
        ts += 120
        engine.apply_scan(conn, [A] if i % 2 == 0 else [A, B], ts=ts)
    presence = [e for e in events(conn) if e["type"] in ("device_offline", "device_returned")]
    assert len(presence) == 6
    assert presence[-1]["notified"] == engine.SILENT
    assert presence[0]["notified"] == 0


def test_prune(conn):
    engine.apply_scan(conn, [A], ts=1000)
    removed = engine.prune(conn, ts=1000 + 365 * 86400)
    assert removed["events"] >= 1
