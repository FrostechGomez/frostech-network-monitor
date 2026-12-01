"""SQLite access helpers. Every query in FNM is parameterised."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from importlib import resources
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 1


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


def init_db(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='meta'"
    ).fetchone()
    if row is None:
        conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
    schema = resources.files("fnm").joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema)
    conn.execute(
        "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    conn.execute(
        "INSERT OR IGNORE INTO scanner_state(id, status) VALUES (1, 'stopped')"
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
