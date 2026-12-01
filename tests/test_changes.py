from fnm import changes, devices, engine, settings
from fnm.arpscan import Host

A = Host("192.168.1.10", "00:11:22:33:44:01", "Vendor A")
B = Host("192.168.1.11", "00:11:22:33:44:02", "Vendor B")
C = Host("192.168.1.12", "00:11:22:33:44:03", None)
T0 = 1_700_000_000


def dev_id(conn, mac):
    return conn.execute("SELECT id FROM devices WHERE mac=?", (mac,)).fetchone()[0]


def add_user(conn):
    return conn.execute(
        "INSERT INTO users(username, password_hash, created_at) VALUES ('frost', 'x', 1)"
    ).lastrowid


def test_visit_rolls_after_inactivity(conn):
    uid = add_user(conn)
    changes.touch(conn, uid, ts=T0)
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    assert row["last_active_at"] == T0 and row["visit_since"] == T0 - changes.FIRST_VISIT_WINDOW
    changes.touch(conn, uid, ts=T0 + 30)          # throttled: no write
    changes.touch(conn, uid, ts=T0 + 600)         # same visit
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    assert row["last_active_at"] == T0 + 600 and row["visit_since"] == T0 - changes.FIRST_VISIT_WINDOW
    changes.touch(conn, uid, ts=T0 + 600 + changes.VISIT_GAP + 1)   # new visit
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    assert row["visit_since"] == T0 + 600
    assert changes.acknowledge(conn, uid, ts=T0 + 9999) == T0 + 9999


def test_since_last_visit_groups(conn):
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1})
    engine.apply_scan(conn, [A, B], ts=T0)                     # baseline
    since = T0 + 10
    engine.apply_scan(conn, [Host("192.168.1.50", A.mac, A.vendor), C], ts=T0 + 300)
    engine.apply_scan(conn, [Host("192.168.1.51", A.mac, A.vendor), C], ts=T0 + 600)
    a, b, c = (dev_id(conn, h.mac) for h in (A, B, C))
    devices.update(conn, a, {"category": "server"}, "telegram:42")
    devices.set_trust(conn, a, "approved", "telegram:42")
    devices.update(conn, c, {"category": "phone"}, "user:frost")   # own edit: hidden
    devices.update(conn, b, {"name": "renamed"}, "telegram:42")     # not a classification

    out = changes.since_last_visit(conn, since, own_actor="user:frost", ts=T0 + 700)
    assert [i["device_id"] for i in out["new"]["items"]] == [c]
    assert [i["device_id"] for i in out["gone"]["items"]] == [b]
    ip = out["ip_changed"]["items"]
    assert len(ip) == 1 and ip[0]["old_ip"] == "192.168.1.10" and ip[0]["ip"] == "192.168.1.51"
    assert ip[0]["changes"] == 2
    rc = out["reclassified"]["items"]
    assert len(rc) == 1 and rc[0]["device_id"] == a
    assert rc[0]["fields"] == {"category": {"from": "unknown", "to": "server"},
                               "trust": {"from": "pending", "to": "approved"}}
    assert out["total"] == 4 and out["truncated"] is False


def test_returned_device_and_reverted_ip_are_not_listed(conn):
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1})
    engine.apply_scan(conn, [A, B], ts=T0)
    engine.apply_scan(conn, [Host("192.168.1.50", A.mac, A.vendor)], ts=T0 + 300)
    engine.apply_scan(conn, [A, B], ts=T0 + 600)
    out = changes.since_last_visit(conn, T0 + 10, ts=T0 + 700)
    assert out["total"] == 0


def test_deleted_device_by_someone_else(conn):
    engine.apply_scan(conn, [A], ts=T0)
    devices.delete(conn, dev_id(conn, A.mac), "telegram:42")
    out = changes.since_last_visit(conn, 0, own_actor="user:frost")
    assert out["gone"]["count"] == 1 and out["gone"]["items"][0]["deleted"] is True
    assert out["truncated"] is True


