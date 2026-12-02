"""SQLite access helpers. Every query in FNM is parameterised."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from importlib import resources
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 7

# Statements that bring an existing database from version N-1 to N. They only
# touch columns: new tables and indexes come from ``schema.sql`` (CREATE IF NOT
# EXISTS), which always describes the latest version and runs after them.
MIGRATIONS: dict[int, list[str]] = {
    2: [
        "ALTER TABLE users ADD COLUMN last_active_at INTEGER",
        "ALTER TABLE users ADD COLUMN visit_since INTEGER",
        "ALTER TABLE devices ADD COLUMN hostname TEXT",
        "ALTER TABLE devices ADD COLUMN hostname_source TEXT",
        "ALTER TABLE devices ADD COLUMN names_checked_at INTEGER",
    ],
    3: [
        "ALTER TABLE devices ADD COLUMN model TEXT",
        "ALTER TABLE devices ADD COLUMN manufacturer TEXT",
        "ALTER TABLE devices ADD COLUMN category_source TEXT",
        "ALTER TABLE devices ADD COLUMN category_reason TEXT",
        "ALTER TABLE devices ADD COLUMN ha_publish INTEGER",
        # Before 0.4 only people set categories: keep them out of reach of the classifier.
        "UPDATE devices SET category_source='user' WHERE category!='unknown'",
    ],
    4: [
        "ALTER TABLE devices ADD COLUMN os TEXT",
    ],
    5: [
        "ALTER TABLE devices ADD COLUMN web_title TEXT",
        "ALTER TABLE devices ADD COLUMN web_server TEXT",
        "ALTER TABLE devices ADD COLUMN web_port INTEGER",
    ],
    6: [            # names from the router's client list ("router"); router_clients is in schema.sql
        # (a database older than v2 has no device_names yet: create it so the copy works)
        "CREATE TABLE IF NOT EXISTS device_names (device_id INTEGER NOT NULL, source TEXT NOT NULL,"
        " name TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,"
        " PRIMARY KEY (device_id, source))",
        "CREATE TABLE device_names_v6 ("
        " device_id INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,"
        " source TEXT NOT NULL CHECK (source IN ('router','dhcp','mdns','netbios','dns')),"
        " name TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,"
        " PRIMARY KEY (device_id, source))",
        "INSERT INTO device_names_v6 SELECT device_id, source, name, first_seen, last_seen FROM device_names",
        "DROP TABLE device_names",
        "ALTER TABLE device_names_v6 RENAME TO device_names",
    ],
    7: [            # connection history, rebuilt from the presence events still kept
        "CREATE TABLE IF NOT EXISTS connections (id INTEGER PRIMARY KEY,"
        " device_id INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,"
        " started_at INTEGER NOT NULL, ended_at INTEGER)",
        "INSERT INTO connections(device_id, started_at, ended_at)"
        " SELECT s.device_id, s.ts, (SELECT COALESCE(json_extract(o.data, '$.last_seen'), o.ts)"
        "  FROM events o WHERE o.device_id=s.device_id AND o.type='device_offline' AND o.ts>=s.ts"
        "  ORDER BY o.ts, o.id LIMIT 1)"
        " FROM events s JOIN devices d ON d.id=s.device_id"
        " WHERE s.type IN ('device_new', 'device_returned', 'baseline_device') ORDER BY s.ts, s.id",
        # offline devices whose closing event was pruned end at their last answer
        "UPDATE connections SET ended_at=(SELECT last_seen FROM devices d WHERE d.id=connections.device_id)"
        " WHERE ended_at IS NULL AND device_id IN (SELECT id FROM devices WHERE presence!='online')",
        # at most one open stretch per device
        "UPDATE connections SET ended_at=started_at WHERE ended_at IS NULL AND id NOT IN"
        " (SELECT MAX(id) FROM connections WHERE ended_at IS NULL GROUP BY device_id)",
        # online devices with no open stretch (their events were pruned)
        "INSERT INTO connections(device_id, started_at)"
        " SELECT d.id, COALESCE((SELECT MAX(c.ended_at) FROM connections c WHERE c.device_id=d.id), d.first_seen)"
        " FROM devices d WHERE d.presence='online'"
        " AND d.id NOT IN (SELECT device_id FROM connections WHERE ended_at IS NULL)",
    ],
}


class MigrationError(RuntimeError):
    pass


def now() -> int:
    return int(time.time())


def connect(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=15, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


def schema_version(conn: sqlite3.Connection) -> int | None:
    """Version stored in ``meta``; ``None`` for an empty database."""
    has_meta = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'"
    ).fetchone()
    if has_meta is None:
        return None
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    return int(row["value"]) if row else 1


def _migrate(conn: sqlite3.Connection, current: int) -> None:
    if current > SCHEMA_VERSION:
        raise MigrationError(
            f"database schema v{current} is newer than this FNM (v{SCHEMA_VERSION})")
    if current == SCHEMA_VERSION:
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Re-read inside the lock: the other service may have migrated meanwhile.
        current = schema_version(conn) or SCHEMA_VERSION
        for version in range(current + 1, SCHEMA_VERSION + 1):
            for stmt in MIGRATIONS.get(version, []):
                conn.execute(stmt)
        conn.execute(
            "UPDATE meta SET value=? WHERE key='schema_version'", (str(SCHEMA_VERSION),))
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def init_db(conn: sqlite3.Connection) -> None:
    current = schema_version(conn)
    if current is None:
        conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
    else:
        _migrate(conn, current)
    schema = resources.files("fnm").joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema)
    conn.execute(
        "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    conn.execute(
        "INSERT OR IGNORE INTO scanner_state(id, status) VALUES (1, 'stopped')"
    )
    conn.execute(
        "INSERT OR IGNORE INTO resolver_state(id, status) VALUES (1, 'stopped')"
    )


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def add_event(
    conn: sqlite3.Connection,
    type_: str,
    *,
    device_id: int | None = None,
    severity: str = "info",
    actor: str = "system",
    data: dict[str, Any] | None = None,
    notified: int = 0,
    ts: int | None = None,
) -> int:
    cur = conn.execute(
        "INSERT INTO events(ts, type, severity, device_id, actor, data, notified)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            ts if ts is not None else now(),
            type_,
            severity,
            device_id,
            actor,
            json.dumps(data or {}, ensure_ascii=False),
            notified,
        ),
    )
    return int(cur.lastrowid)


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None
