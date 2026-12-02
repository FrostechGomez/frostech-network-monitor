"""Persist discovered names and keep ``devices.hostname`` in sync."""

from __future__ import annotations

import sqlite3

from ..db import add_event
from . import PRIORITY
from .clean import is_generic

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
    # A specific name ("iPhone-de-Ana" from mDNS) beats a generic one ("iPhone" from DHCP).
    best = min(rows, key=lambda r: (is_generic(r["name"]), PRIORITY.get(r["source"], 99)), default=None)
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


# --------------------------------------------------------------------- identity
SERVICE_TTL = 30 * 86400   # forget a service not announced for a month


def save_services(conn: sqlite3.Connection, device_id: int, source: str,
                  services: dict[str, str | None], ts: int) -> bool:
    """Replace the services ``source`` announced for a device. Empty input keeps the old ones
    (a device that did not answer this time has not stopped offering them)."""
    if not services:
        return False
    before = {r["type"]: r["name"] for r in conn.execute(
        "SELECT type, name FROM device_services WHERE device_id=? AND source=?", (device_id, source))}
    for stype, name in services.items():
        conn.execute(
            "INSERT INTO device_services(device_id, source, type, name, last_seen) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(device_id, source, type) DO UPDATE SET"
            " name=COALESCE(excluded.name, device_services.name), last_seen=excluded.last_seen",
            (device_id, source, stype, name, ts))
    conn.execute("DELETE FROM device_services WHERE device_id=? AND source=? AND last_seen<?",
                 (device_id, source, ts - SERVICE_TTL))
    return set(before) != set(services) or any(
        name and before.get(t) != name for t, name in services.items())


def set_identity(conn: sqlite3.Connection, device_id: int, model: str | None,
                 manufacturer: str | None) -> bool:
    cur = conn.execute(
        "UPDATE devices SET model=COALESCE(?, model), manufacturer=COALESCE(?, manufacturer)"
        " WHERE id=? AND (COALESCE(?, model) IS NOT model OR COALESCE(?, manufacturer) IS NOT manufacturer)",
        (model, manufacturer, device_id, model, manufacturer))
    return cur.rowcount > 0


def set_web(conn: sqlite3.Connection, device_id: int, info) -> bool:
    """Remember what the device's admin page said (title or login realm, server)."""
    cur = conn.execute(
        "UPDATE devices SET web_title=?, web_server=?, web_port=? WHERE id=?"
        " AND (web_title IS NOT ? OR web_server IS NOT ? OR web_port IS NOT ?)",
        (info.summary(), info.server, info.port, device_id, info.summary(), info.server, info.port))
    return cur.rowcount > 0


def evidence(conn: sqlite3.Connection, device_id: int, dev=None):
    """Everything FNM knows about a device, as :class:`fnm.classify.Evidence`."""
    from ..classify import Evidence
    if dev is None:
        dev = conn.execute("SELECT hostname, vendor, model, manufacturer, os, web_title, web_server"
                           " FROM devices WHERE id=?", (device_id,)).fetchone()
    rows = conn.execute("SELECT source, type FROM device_services WHERE device_id=?",
                        (device_id,)).fetchall()
    return Evidence(
        services=[r["type"] for r in rows if r["source"] == "mdns"],
        upnp_type=next((r["type"] for r in rows if r["source"] == "ssdp"), None),
        model=dev["model"], manufacturer=dev["manufacturer"],
        hostname=dev["hostname"], vendor=dev["vendor"], os=dev["os"],
        web=" · ".join(filter(None, (dev["web_title"], dev["web_server"]))) or None)


def auto_classify(conn: sqlite3.Connection, device_id: int, ts: int) -> str | None:
    """Apply :func:`fnm.classify.classify` unless a person owns the category.

    Fills ``unknown`` devices and keeps refining ones it filled itself; never
    touches a category set by someone (``category_source='user'``).
    Returns the new category when it changed.
    """
    from ..classify import classify
    dev = conn.execute(
        "SELECT category, category_source, category_reason, hostname, vendor, model, manufacturer, os,"
        " web_title, web_server"
        " FROM devices WHERE id=?", (device_id,)).fetchone()
    if dev is None or dev["category_source"] == "user":
        return None
    if dev["category_source"] is None and dev["category"] != "unknown":
        return None
    guess = classify(evidence(conn, device_id, dev))
    if guess is None or (guess.category == dev["category"] and guess.reason == dev["category_reason"]):
        return None
    conn.execute("UPDATE devices SET category=?, category_source='auto', category_reason=? WHERE id=?",
                 (guess.category, guess.reason[:120], device_id))
    if guess.category == dev["category"]:
        return None
    add_event(conn, "device_classified", device_id=device_id, actor="names", notified=SILENT,
              data={"from": dev["category"], "to": guess.category, "reason": guess.reason[:120]}, ts=ts)
    return guess.category
