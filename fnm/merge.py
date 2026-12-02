"""Duplicate devices: the same phone seen with several private MACs.

Phones and laptops rotate their Wi-Fi MAC ("private address"), so the scanner
sees a brand-new device each time. Two devices are suggested as the same one
when they share a host name and **were never online at the same time** (two
devices that answer in the same scan are, by definition, two devices).

Merging keeps the *target* (normally the older, already classified device):
history, IPs, names and services of the *source* move to it, the source's MAC
becomes an extra MAC of the target (``device_macs``) so the scanner keeps
matching it, and the source row is deleted. It cannot be undone; a
``device_merged`` event keeps the source's data for the record.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from .db import add_event, now, transaction
from .names import store
from .names.clean import GENERIC_NAMES

SILENT = 2
# Default host names shared by many unrelated devices: never evidence of identity.
GENERIC = GENERIC_NAMES


def _usable(hostname: str | None) -> bool:
    return bool(hostname) and hostname.strip().lower() not in GENERIC  # type: ignore[union-attr]


def suggest(conn: sqlite3.Connection, device_id: int) -> list[dict[str, Any]]:
    """Devices that look like the same physical one as ``device_id``."""
    dev = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
    if dev is None or not _usable(dev["hostname"]):
        return []
    rows = conn.execute(
        "SELECT * FROM devices WHERE id!=? AND hostname IS NOT NULL AND lower(hostname)=lower(?)"
        " AND (is_random_mac=1 OR ?=1)"
        " AND (last_seen < ? OR first_seen > ?)"      # never online together
        " ORDER BY first_seen LIMIT 5",
        (device_id, dev["hostname"], dev["is_random_mac"], dev["first_seen"], dev["last_seen"]),
    ).fetchall()
    out = []
    for r in rows:
        older = r["first_seen"] <= dev["first_seen"]
        out.append({
            "id": r["id"], "name": r["name"], "hostname": r["hostname"], "mac": r["mac"],
            "ip": r["ip"], "vendor": r["vendor"], "category": r["category"], "trust": r["trust"],
            "presence": r["presence"], "first_seen": r["first_seen"], "last_seen": r["last_seen"],
            "is_random_mac": bool(r["is_random_mac"]), "reason": "hostname",
            # Keep the older device: it usually carries the name and approval.
            "into": r["id"] if older else device_id,
            "source": device_id if older else r["id"],
        })
    return out


class MergeError(ValueError):
    pass


def merge(conn: sqlite3.Connection, target_id: int, source_id: int, actor: str,
          ts: int | None = None) -> dict[str, Any]:
    ts = ts if ts is not None else now()
    if target_id == source_id:
        raise MergeError("same_device")
    with transaction(conn):
        tgt = conn.execute("SELECT * FROM devices WHERE id=?", (target_id,)).fetchone()
        src = conn.execute("SELECT * FROM devices WHERE id=?", (source_id,)).fetchone()
        if tgt is None or src is None:
            raise MergeError("device_not_found")
        newer = src if src["last_seen"] > tgt["last_seen"] else tgt

        # Pending notifications of the source are moot: it is not a new device.
        conn.execute("UPDATE events SET notified=? WHERE device_id=? AND notified=0",
                     (SILENT, source_id))
        conn.execute("UPDATE events SET device_id=? WHERE device_id=?", (target_id, source_id))
        conn.execute(
            "INSERT INTO ip_history(device_id, ip, first_seen, last_seen)"
            " SELECT ?, ip, first_seen, last_seen FROM ip_history WHERE device_id=?"
            " ON CONFLICT(device_id, ip) DO UPDATE SET"
            " first_seen=MIN(ip_history.first_seen, excluded.first_seen),"
            " last_seen=MAX(ip_history.last_seen, excluded.last_seen)", (target_id, source_id))
        conn.execute(
            "INSERT INTO device_names(device_id, source, name, first_seen, last_seen)"
            " SELECT ?, source, name, first_seen, last_seen FROM device_names WHERE device_id=?"
            " ON CONFLICT(device_id, source) DO UPDATE SET name=excluded.name,"
            " first_seen=excluded.first_seen, last_seen=excluded.last_seen"
            " WHERE excluded.last_seen > device_names.last_seen", (target_id, source_id))
        conn.execute(
            "INSERT INTO device_services(device_id, source, type, name, last_seen)"
            " SELECT ?, source, type, name, last_seen FROM device_services WHERE device_id=?"
            " ON CONFLICT(device_id, source, type) DO UPDATE SET"
            " last_seen=MAX(device_services.last_seen, excluded.last_seen),"
            " name=COALESCE(device_services.name, excluded.name)", (target_id, source_id))
        conn.execute("UPDATE device_macs SET device_id=? WHERE device_id=?", (target_id, source_id))
        # Connection history: both histories, and only the newer device's stretch stays open.
        conn.execute("UPDATE connections SET ended_at=MAX(started_at, ?) WHERE device_id=? AND ended_at IS NULL",
                     ((src if newer is tgt else tgt)["last_seen"], (source_id if newer is tgt else target_id)))
        conn.execute("UPDATE connections SET device_id=? WHERE device_id=?", (target_id, source_id))
        conn.execute("DELETE FROM devices WHERE id=?", (source_id,))
        conn.execute("INSERT OR REPLACE INTO device_macs(mac, device_id, first_seen, last_seen)"
                     " VALUES (?, ?, ?, ?)",
                     (src["mac"], target_id, src["first_seen"], src["last_seen"]))

        take_category = tgt["category_source"] != "user" and src["category_source"] == "user"
        conn.execute(
            "UPDATE devices SET first_seen=?, last_seen=?, ip=?, presence=?, missed_scans=?,"
            " name=COALESCE(name, ?), owner=COALESCE(owner, ?), notes=COALESCE(notes, ?),"
            " vendor=COALESCE(vendor, ?), model=COALESCE(model, ?),"
            " manufacturer=COALESCE(manufacturer, ?), ha_publish=COALESCE(ha_publish, ?),"
            " category=?, category_source=?, category_reason=?, updated_at=? WHERE id=?",
            (min(tgt["first_seen"], src["first_seen"]), max(tgt["last_seen"], src["last_seen"]),
             newer["ip"], newer["presence"], newer["missed_scans"],
             src["name"], src["owner"], src["notes"], src["vendor"], src["model"],
             src["manufacturer"], src["ha_publish"],
             *((src["category"], src["category_source"], src["category_reason"]) if take_category
               else (tgt["category"], tgt["category_source"], tgt["category_reason"])),
             ts, target_id))
        store.refresh_best(conn, target_id, ts)
        add_event(conn, "device_merged", device_id=target_id, actor=actor, notified=SILENT, ts=ts,
                  data={"source": {k: src[k] for k in ("id", "mac", "name", "hostname", "ip",
                                                       "vendor", "trust", "first_seen", "last_seen")}})
        dev = conn.execute("SELECT * FROM devices WHERE id=?", (target_id,)).fetchone()
    return dict(dev)


def other_macs(conn: sqlite3.Connection, device_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        "SELECT mac, first_seen, last_seen FROM device_macs WHERE device_id=? ORDER BY last_seen DESC",
        (device_id,))]
