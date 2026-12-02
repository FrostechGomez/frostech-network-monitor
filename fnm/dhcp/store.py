"""Persist DHCP observations and apply them to devices (SQLite only, no I/O)."""

from __future__ import annotations

import sqlite3

from .fingerprint import guess_os
from .packet import Observation

REFRESH = 300      # rewrite an unchanged observation at most every 5 minutes (SD card)


def record(conn: sqlite3.Connection, obs: Observation, ts: int) -> bool:
    """Upsert what a MAC said. Returns True when the row was written."""
    row = conn.execute("SELECT hostname, vendor_class, fingerprint, requested_ip, last_seen"
                       " FROM dhcp_clients WHERE mac=?", (obs.mac,)).fetchone()
    hostname = obs.hostname or (row["hostname"] if row else None)
    vendor = obs.vendor_class or (row["vendor_class"] if row else None)
    fp = obs.fingerprint or (row["fingerprint"] if row else None)
    req = obs.requested_ip or (row["requested_ip"] if row else None)
    if row and (hostname, vendor, fp, req) == (row["hostname"], row["vendor_class"],
                                               row["fingerprint"], row["requested_ip"]) \
            and ts - row["last_seen"] < REFRESH:
        return False
    conn.execute(
        "INSERT INTO dhcp_clients(mac, hostname, vendor_class, fingerprint, os, requested_ip,"
        " first_seen, last_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(mac) DO UPDATE SET hostname=excluded.hostname,"
        " vendor_class=excluded.vendor_class, fingerprint=excluded.fingerprint, os=excluded.os,"
        " requested_ip=excluded.requested_ip, last_seen=excluded.last_seen",
        (obs.mac, hostname, vendor, fp, guess_os(vendor, fp), req, ts, ts))
    return True


def for_device(conn: sqlite3.Connection, device_id: int) -> dict | None:
    """The most recent observation of any MAC of the device (merged MACs included)."""
    row = conn.execute(
        "SELECT c.* FROM dhcp_clients c WHERE c.mac IN ("
        " SELECT mac FROM devices WHERE id=? UNION SELECT mac FROM device_macs WHERE device_id=?)"
        " ORDER BY c.last_seen DESC LIMIT 1", (device_id, device_id)).fetchone()
    return dict(row) if row else None


def apply(conn: sqlite3.Connection, device_id: int, ts: int) -> bool:
    """Copy the DHCP host name (source ``dhcp``) and OS onto the device."""
    from ..names import store as names_store
    obs = for_device(conn, device_id)
    if obs is None:
        return False
    changed = False
    if obs["hostname"]:
        changed = names_store.save(conn, device_id, {"dhcp": obs["hostname"]}, ts)
    cur = conn.execute("UPDATE devices SET os=? WHERE id=? AND os IS NOT ?",
                       (obs["os"], device_id, obs["os"]))
    return changed or cur.rowcount > 0


def devices_heard_since(conn: sqlite3.Connection, since: int) -> list[int]:
    rows = conn.execute(
        "SELECT DISTINCT d.id FROM dhcp_clients c JOIN devices d ON d.mac=c.mac WHERE c.last_seen>=?"
        " UNION SELECT DISTINCT m.device_id FROM dhcp_clients c JOIN device_macs m ON m.mac=c.mac"
        " WHERE c.last_seen>=?", (since, since)).fetchall()
    return [int(r[0]) for r in rows]
