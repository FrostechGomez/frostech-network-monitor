"""Keep the router's client list and copy its names onto devices."""

from __future__ import annotations

import sqlite3

from ..names import store as names_store
from . import RouterClient

REFRESH = 3600        # rewrite an unchanged row at most once an hour (SD card)


def record(conn: sqlite3.Connection, clients: list[RouterClient], ts: int) -> int:
    """Upsert the clients. Returns how many rows were new or changed."""
    changed = 0
    for c in clients:
        row = conn.execute("SELECT * FROM router_clients WHERE mac=?", (c.mac,)).fetchone()
        values = (c.ip, c.hostname, c.label, c.interface, c.ssid,
                  None if c.active is None else int(c.active))
        if row is None:
            conn.execute("INSERT INTO router_clients(mac, ip, hostname, label, interface, ssid, active,"
                         " first_seen, last_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (c.mac, *values, ts, ts))
            changed += 1
        elif tuple(row[k] for k in ("ip", "hostname", "label", "interface", "ssid", "active")) != values:
            conn.execute("UPDATE router_clients SET ip=?, hostname=?, label=?, interface=?, ssid=?,"
                         " active=?, last_seen=? WHERE mac=?", (*values, ts, c.mac))
            changed += 1
        elif ts - row["last_seen"] >= REFRESH:
            conn.execute("UPDATE router_clients SET last_seen=? WHERE mac=?", (ts, c.mac))
    return changed


def for_device(conn: sqlite3.Connection, device_id: int) -> dict | None:
    row = conn.execute(
        "SELECT r.* FROM router_clients r WHERE r.mac IN ("
        " SELECT mac FROM devices WHERE id=? UNION SELECT mac FROM device_macs WHERE device_id=?)"
        " ORDER BY r.last_seen DESC LIMIT 1", (device_id, device_id)).fetchone()
    return dict(row) if row else None


def apply(conn: sqlite3.Connection, ts: int) -> int:
    """Save each known device's router name (source ``router``). Returns devices renamed."""
    renamed = 0
    rows = conn.execute(
        "SELECT d.id AS device_id, r.hostname, r.label FROM router_clients r"
        " JOIN devices d ON d.mac=r.mac"
        " UNION SELECT m.device_id, r.hostname, r.label FROM router_clients r"
        " JOIN device_macs m ON m.mac=r.mac").fetchall()
    for r in rows:
        name = r["label"] or r["hostname"]
        if name and names_store.save(conn, r["device_id"], {"router": name[:64]}, ts):
            names_store.auto_classify(conn, r["device_id"], ts)
            renamed += 1
    return renamed
