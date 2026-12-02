"""Presence / event engine.

Pure database logic, independent of how hosts were discovered, so that it can
be unit-tested with synthetic scan results.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from . import settings as settings_mod
from .arpscan import Host
from .db import add_event, now as _now, transaction
from .dhcp import store as dhcp_store
from .names import store as names_store
from .netutil import is_random_mac

# Events that are recorded but never produce a notification by themselves.
SILENT = 2


@dataclass
class ApplyStats:
    found: int = 0
    new: int = 0
    returned: int = 0
    offline: int = 0
    ip_changes: int = 0
    baseline: bool = False
    event_ids: list[int] = field(default_factory=list)


def _transitions_in_window(conn: sqlite3.Connection, device_id: int, since: int) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM events WHERE device_id=? AND ts>=?"
        " AND type IN ('device_offline','device_returned')",
        (device_id, since),
    ).fetchone()
    return int(row[0])


def _recently_notified(conn: sqlite3.Connection, device_id: int, type_: str, since: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM events WHERE device_id=? AND type=? AND ts>=? AND notified=1 LIMIT 1",
        (device_id, type_, since),
    ).fetchone()
    return row is not None


def apply_scan(
    conn: sqlite3.Connection,
    hosts: list[Host],
    *,
    duplicates: list[Host] | None = None,
    ts: int | None = None,
) -> ApplyStats:
    """Merge a *successful* scan into the inventory and emit events.

    Must never be called for failed scans: a failure is not evidence that
    devices disappeared.
    """
    ts = ts if ts is not None else _now()
    cfg = settings_mod.get_all(conn)
    stats = ApplyStats(found=len(hosts))
    baseline = not cfg["baseline_done"]
    stats.baseline = baseline
    flap_since = ts - cfg["flap_window_minutes"] * 60
    cooldown_since = ts - cfg["notify_cooldown_minutes"] * 60

    def presence_notify_flag(device_id: int, type_: str) -> int:
        # Suppress notification for flapping devices or within cooldown.
        if _transitions_in_window(conn, device_id, flap_since) >= cfg["flap_threshold"]:
            return SILENT
        if cfg["notify_cooldown_minutes"] and _recently_notified(conn, device_id, type_, cooldown_since):
            return SILENT
        return 0

    with transaction(conn):
        seen_ids: set[int] = set()
        for h in hosts:
            row = conn.execute(
                "SELECT id, ip, presence, vendor FROM devices WHERE mac=?", (h.mac,)
            ).fetchone()
            if row is None:
                # A MAC merged into another device (e.g. an old private MAC that came back).
                row = conn.execute(
                    "SELECT d.id, d.ip, d.presence, d.vendor FROM device_macs m"
                    " JOIN devices d ON d.id=m.device_id WHERE m.mac=?", (h.mac,)
                ).fetchone()
                if row is not None:
                    conn.execute("UPDATE device_macs SET last_seen=? WHERE mac=?", (ts, h.mac))
            if row is not None and int(row["id"]) in seen_ids:
                continue      # same device answered with two of its MACs: count it once
            if row is None:
                cur = conn.execute(
                    "INSERT INTO devices(mac, ip, vendor, first_seen, last_seen, presence,"
                    " trust, is_random_mac, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, 'online', 'pending', ?, ?, ?)",
                    (h.mac, h.ip, h.vendor, ts, ts, int(is_random_mac(h.mac)), ts, ts),
                )
                dev_id = int(cur.lastrowid)
                conn.execute(
                    "INSERT INTO ip_history(device_id, ip, first_seen, last_seen) VALUES (?, ?, ?, ?)",
                    (dev_id, h.ip, ts, ts),
                )
                conn.execute("INSERT INTO connections(device_id, started_at) VALUES (?, ?)", (dev_id, ts))
                stats.new += 1
                # fnm-dhcp usually heard the device join before this scan: name it now,
                # so the "new device" alert already says what it is.
                if dhcp_store.apply(conn, dev_id, ts):
                    names_store.auto_classify(conn, dev_id, ts)
                if baseline:
                    add_event(conn, "baseline_device", device_id=dev_id, actor="scanner",
                              data={"ip": h.ip, "mac": h.mac}, notified=SILENT, ts=ts)
                else:
                    stats.event_ids.append(add_event(
                        conn, "device_new", device_id=dev_id, severity="notice", actor="scanner",
                        data={"ip": h.ip, "mac": h.mac, "vendor": h.vendor,
                              "random_mac": is_random_mac(h.mac)}, ts=ts))
                seen_ids.add(dev_id)
                continue

            dev_id = int(row["id"])
            seen_ids.add(dev_id)
            if row["ip"] != h.ip:
                stats.ip_changes += 1
                add_event(conn, "ip_changed", device_id=dev_id, severity="notice", actor="scanner",
                          data={"old_ip": row["ip"], "new_ip": h.ip}, ts=ts,
                          notified=presence_notify_flag(dev_id, "ip_changed"))
            conn.execute(
                "INSERT INTO ip_history(device_id, ip, first_seen, last_seen) VALUES (?, ?, ?, ?)"
                " ON CONFLICT(device_id, ip) DO UPDATE SET last_seen=excluded.last_seen",
                (dev_id, h.ip, ts, ts),
            )
            if row["presence"] == "offline":
                stats.returned += 1
                add_event(conn, "device_returned", device_id=dev_id, actor="scanner",
                          data={"ip": h.ip}, ts=ts,
                          notified=presence_notify_flag(dev_id, "device_returned"))
            vendor = h.vendor or row["vendor"]     # the vendor database may have improved
            conn.execute(
                "UPDATE devices SET ip=?, vendor=?, last_seen=?, presence='online', missed_scans=0"
                " WHERE id=?",
                (h.ip, vendor, ts, dev_id),
            )
            if vendor != row["vendor"]:
                names_store.auto_classify(conn, dev_id, ts)
            if row["presence"] != "online":
                open_connection(conn, dev_id, ts)

        # Devices not seen in this scan.
        offline_after = cfg["offline_after_minutes"] * 60
        rows = conn.execute(
            "SELECT id, ip, last_seen, missed_scans FROM devices WHERE presence != 'offline'"
        ).fetchall()
        for r in rows:
            if r["id"] in seen_ids:
                continue
            missed = int(r["missed_scans"]) + 1
            if missed >= cfg["offline_missed_scans"] and ts - int(r["last_seen"]) >= offline_after:
                conn.execute(
                    "UPDATE devices SET presence='offline', missed_scans=? WHERE id=?",
                    (missed, r["id"]),
                )
                stats.offline += 1
                close_connection(conn, int(r["id"]), int(r["last_seen"]))
                add_event(conn, "device_offline", device_id=r["id"], actor="scanner",
                          data={"ip": r["ip"], "last_seen": r["last_seen"]}, ts=ts,
                          notified=presence_notify_flag(int(r["id"]), "device_offline"))
            else:
                conn.execute("UPDATE devices SET missed_scans=? WHERE id=?", (missed, r["id"]))

        for d in duplicates or []:
            add_event(conn, "duplicate_reply", severity="warning", actor="scanner",
                      data={"ip": d.ip, "mac": d.mac}, notified=SILENT, ts=ts)

        if baseline:
            settings_mod.update(conn, {"baseline_done": True})
            add_event(conn, "baseline_completed", severity="notice", actor="scanner",
                      data={"devices": stats.new}, ts=ts)
    return stats


def open_connection(conn: sqlite3.Connection, device_id: int, ts: int) -> None:
    """Start a connection stretch unless one is already open."""
    conn.execute("INSERT INTO connections(device_id, started_at) SELECT ?, ?"
                 " WHERE NOT EXISTS (SELECT 1 FROM connections WHERE device_id=? AND ended_at IS NULL)",
                 (device_id, ts, device_id))


def close_connection(conn: sqlite3.Connection, device_id: int, last_seen: int) -> None:
    """End the open stretch at the device's last answer (not when FNM noticed)."""
    conn.execute("UPDATE connections SET ended_at=MAX(started_at, ?) WHERE device_id=? AND ended_at IS NULL",
                 (last_seen, device_id))


def prune(conn: sqlite3.Connection, ts: int | None = None) -> dict[str, int]:
    ts = ts if ts is not None else _now()
    cfg = settings_mod.get_all(conn)
    with transaction(conn):
        ev = conn.execute(
            "DELETE FROM events WHERE ts < ?", (ts - cfg["events_retention_days"] * 86400,)
        ).rowcount
        sc = conn.execute(
            "DELETE FROM scan_runs WHERE started_at < ?", (ts - cfg["scans_retention_days"] * 86400,)
        ).rowcount
        conn.execute("DELETE FROM connections WHERE ended_at < ?", (ts - cfg["events_retention_days"] * 86400,))
        conn.execute("DELETE FROM scan_requests WHERE requested_at < ?", (ts - 86400,))
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (ts,))
        conn.execute("DELETE FROM login_attempts WHERE ts < ?", (ts - 86400,))
    return {"events": ev, "scan_runs": sc}
