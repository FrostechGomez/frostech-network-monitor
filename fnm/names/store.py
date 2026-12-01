"""Persist discovered names and keep ``devices.hostname`` in sync."""

from __future__ import annotations

import sqlite3

from ..db import add_event
from . import PRIORITY

SILENT = 2
REFRESH_LAST_SEEN = 3600   # rewrite an unchanged name at most once an hour (SD card)


def save(conn: sqlite3.Connection, device_id: int, names: dict[str, str], ts: int) -> bool:
    """Upsert ``{source: name}`` for a device. Returns True if anything changed."""
    changed = False
    for source, name in names.items():
        row = conn.execute("SELECT name, last_seen FROM device_names WHERE device_id=? AND source=?",
                           (device_id, source)).fetchone()
        if row is None:
            conn.execute("INSERT INTO device_names(device_id, source, name, first_seen, last_seen)"
                         " VALUES (?, ?, ?, ?, ?)", (device_id, source, name, ts, ts))
            changed = True
        elif row["name"] != name:
            conn.execute("UPDATE device_names SET name=?, first_seen=?, last_seen=?"
                         " WHERE device_id=? AND source=?", (name, ts, ts, device_id, source))
            changed = True
        elif ts - row["last_seen"] >= REFRESH_LAST_SEEN:
            conn.execute("UPDATE device_names SET last_seen=? WHERE device_id=? AND source=?",
                         (ts, device_id, source))
    if changed:
        refresh_best(conn, device_id, ts)
    return changed


def refresh_best(conn: sqlite3.Connection, device_id: int, ts: int) -> None:
    rows = conn.execute("SELECT source, name FROM device_names WHERE device_id=?",
                        (device_id,)).fetchall()
    best = min(rows, key=lambda r: PRIORITY.get(r["source"], 99), default=None)
    dev = conn.execute("SELECT hostname FROM devices WHERE id=?", (device_id,)).fetchone()
    if dev is None:
        return
    new_name, new_src = (best["name"], best["source"]) if best else (None, None)
    conn.execute("UPDATE devices SET hostname=?, hostname_source=? WHERE id=?",
                 (new_name, new_src, device_id))
    if dev["hostname"] and new_name and dev["hostname"] != new_name:
        add_event(conn, "hostname_changed", device_id=device_id, actor="names", notified=SILENT,
                  data={"from": dev["hostname"], "to": new_name, "source": new_src}, ts=ts)


def mark_checked(conn: sqlite3.Connection, device_ids: list[int], ts: int) -> None:
    conn.executemany("UPDATE devices SET names_checked_at=? WHERE id=?",
                     [(ts, i) for i in device_ids])


def forget_all(conn: sqlite3.Connection) -> int:
    n = conn.execute("DELETE FROM device_names").rowcount
    conn.execute("UPDATE devices SET hostname=NULL, hostname_source=NULL, names_checked_at=NULL")
    return n
