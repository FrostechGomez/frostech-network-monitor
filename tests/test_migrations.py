import sqlite3
from pathlib import Path

import pytest

from fnm.db import SCHEMA_VERSION, MigrationError, connect, init_db, schema_version

V1 = (Path(__file__).parent / "fixtures" / "schema_v1.sql").read_text()


def make_v1(path):
    c = connect(path)
    c.executescript(V1)
    c.execute("INSERT INTO meta(key, value) VALUES ('schema_version', '1')")
    c.execute("INSERT INTO users(username, password_hash, created_at) VALUES ('frost', 'x', 1)")
    c.execute("INSERT INTO devices(mac, ip, first_seen, last_seen, created_at, updated_at)"
              " VALUES ('00:00:5e:00:53:01', '192.0.2.1', 1, 1, 1, 1)")
    return c


def test_fresh_database_is_latest(conn):
    assert schema_version(conn) == SCHEMA_VERSION
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(devices)")}
    assert {"hostname", "hostname_source", "names_checked_at"} <= cols


def test_v1_database_migrates_without_data_loss(tmp_path):
    c = make_v1(tmp_path / "fnm.db")
    init_db(c)
    assert schema_version(c) == SCHEMA_VERSION
    dev = c.execute("SELECT * FROM devices").fetchone()
    assert dev["ip"] == "192.0.2.1" and dev["hostname"] is None
    user = c.execute("SELECT * FROM users").fetchone()
    assert user["username"] == "frost" and user["visit_since"] is None
    assert c.execute("SELECT status FROM resolver_state WHERE id=1").fetchone()[0] == "stopped"
    # Idempotent: running it again (the other service starting) is a no-op.
    init_db(c)
    assert schema_version(c) == SCHEMA_VERSION


def test_failed_migration_rolls_back(tmp_path, monkeypatch):
    import fnm.db as db
    c = make_v1(tmp_path / "fnm.db")
    monkeypatch.setitem(db.MIGRATIONS, 2, db.MIGRATIONS[2] + ["ALTER TABLE nope ADD COLUMN x"])
    with pytest.raises(sqlite3.OperationalError):
        init_db(c)
    assert schema_version(c) == 1
    cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
    assert "visit_since" not in cols


def test_newer_database_is_refused(conn):
    conn.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(SCHEMA_VERSION + 1),))
    with pytest.raises(MigrationError):
        init_db(conn)


def test_v3_marks_existing_categories_as_set_by_a_person(tmp_path):
    c = make_v1(tmp_path / "fnm.db")
    c.execute("INSERT INTO devices(mac, ip, category, first_seen, last_seen, created_at, updated_at)"
              " VALUES ('00:00:5e:00:53:02', '192.0.2.2', 'tv', 1, 1, 1, 1)")
    init_db(c)
    rows = dict(c.execute("SELECT mac, category_source FROM devices").fetchall())
    assert rows == {"00:00:5e:00:53:01": None, "00:00:5e:00:53:02": "user"}
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"device_services", "device_macs"} <= tables
