"""“Changes since your last visit”.

A *visit* is a stretch of authenticated activity in the web UI. When a user
comes back after more than :data:`VISIT_GAP` seconds without requests, a new
visit starts and its baseline (``users.visit_since``) moves to the moment the
previous visit ended. The overview then lists what the scanner (or someone
else) changed after that moment, built from the ``events`` table.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import settings as settings_mod
from .db import now as _now

VISIT_GAP = 30 * 60          # inactivity that closes a visit
TOUCH_EVERY = 60             # throttle writes to users.last_active_at (SD card)
FIRST_VISIT_WINDOW = 86400   # baseline for a user with no recorded activity yet
MAX_ITEMS = 50               # per group; counts are always exact


def touch(conn: sqlite3.Connection, user_id: int, ts: int | None = None) -> None:
    """Record activity for ``user_id`` and roll the visit baseline if needed."""
    ts = ts if ts is not None else _now()
    row = conn.execute(
        "SELECT last_active_at, visit_since FROM users WHERE id=?", (user_id,)
    ).fetchone()
    if row is None:
        return
    last, since = row["last_active_at"], row["visit_since"]
    if last is None:
        conn.execute("UPDATE users SET last_active_at=?, visit_since=? WHERE id=?",
                     (ts, since if since is not None else ts - FIRST_VISIT_WINDOW, user_id))
    elif ts - last > VISIT_GAP:
        conn.execute("UPDATE users SET last_active_at=?, visit_since=? WHERE id=?",
                     (ts, last, user_id))
    elif ts - last >= TOUCH_EVERY:
        conn.execute("UPDATE users SET last_active_at=? WHERE id=?", (ts, user_id))


def acknowledge(conn: sqlite3.Connection, user_id: int, ts: int | None = None) -> int:
    ts = ts if ts is not None else _now()
    conn.execute("UPDATE users SET visit_since=?, last_active_at=? WHERE id=?",
                 (ts, ts, user_id))
    return ts


def _device_item(r: sqlite3.Row) -> dict[str, Any]:
    return {
        "device_id": r["device_id"], "name": r["name"], "hostname": r["hostname"],
        "ip": r["ip"], "mac": r["mac"], "vendor": r["vendor"], "category": r["category"],
        "trust": r["trust"], "presence": r["presence"], "is_random_mac": bool(r["is_random_mac"]),
    }


def _events(conn: sqlite3.Connection, since: int, types: tuple[str, ...]) -> list[sqlite3.Row]:
    marks = ",".join("?" * len(types))
    return conn.execute(
        "SELECT e.id, e.ts, e.type, e.actor, e.data, e.device_id,"
        " d.name, d.hostname, d.ip, d.mac, d.vendor, d.category, d.trust, d.presence,"
        " d.is_random_mac, d.first_seen"
        f" FROM events e LEFT JOIN devices d ON d.id=e.device_id"
        f" WHERE e.ts>? AND e.type IN ({marks}) ORDER BY e.id",
        (since, *types),
    ).fetchall()


def _data(r: sqlite3.Row) -> dict[str, Any]:
    try:
        d = json.loads(r["data"] or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def _group(items: list[dict[str, Any]]) -> dict[str, Any]:
    items.sort(key=lambda i: i["ts"], reverse=True)
    return {"count": len(items), "items": items[:MAX_ITEMS]}


def since_last_visit(conn: sqlite3.Connection, since: int, *, own_actor: str | None = None,
                     ts: int | None = None) -> dict[str, Any]:
    """Changes after ``since``. Edits made by ``own_actor`` are left out."""
    ts = ts if ts is not None else _now()
    retention = settings_mod.get(conn, "events_retention_days") * 86400
    rows = _events(conn, since, ("device_new", "device_offline", "device_deleted",
                                 "ip_changed", "device_updated", "trust_changed"))

    new: dict[int, dict] = {}
    gone: dict[Any, dict] = {}
    ips: dict[int, dict] = {}
    reclass: dict[int, dict] = {}
    for r in rows:
        data, dev = _data(r), r["device_id"]
        if r["type"] == "device_new" and dev is not None:
            if r["first_seen"] is not None and r["first_seen"] < r["ts"]:
                continue      # merged into an older device: not new after all
            new[dev] = {**_device_item(r), "ts": r["ts"]}
        elif r["type"] == "device_offline" and dev is not None:
            gone[dev] = {**_device_item(r), "ts": r["ts"], "deleted": False}
        elif r["type"] == "device_deleted" and r["actor"] != own_actor:
            gone[("deleted", r["id"])] = {
                "device_id": None, "name": data.get("name"), "hostname": None,
                "ip": data.get("ip"), "mac": data.get("mac"), "vendor": None,
                "category": None, "trust": None, "presence": None, "is_random_mac": False,
                "ts": r["ts"], "deleted": True,
            }
        elif r["type"] == "ip_changed" and dev is not None:
            item = ips.setdefault(dev, {**_device_item(r), "old_ip": data.get("old_ip"),
                                        "changes": 0})
            item["changes"] += 1
            item["ts"] = r["ts"]
        elif r["type"] in ("device_updated", "trust_changed") and dev is not None:
            if r["actor"] == own_actor:
                continue
            if r["type"] == "trust_changed":
                field, change = "trust", data
            else:
                field, change = "category", (data.get("changes") or {}).get("category")
            if not isinstance(change, dict):
                continue
            item = reclass.setdefault(dev, {**_device_item(r), "fields": {}})
            f = item["fields"].setdefault(field, {"from": change.get("from")})
            f["to"] = change.get("to")
            item["ts"] = r["ts"]
            item["actor"] = r["actor"]

    # A device that went away must still be away; a new one is only listed once.
    gone = {k: v for k, v in gone.items()
            if v["deleted"] or (v["presence"] == "offline" and k not in new)}
    ips = {k: v for k, v in ips.items() if k not in new and v["old_ip"] != v["ip"]}
    for item in reclass.values():
        item["fields"] = {k: v for k, v in item["fields"].items() if v["from"] != v.get("to")}
    reclass = {k: v for k, v in reclass.items() if v["fields"]}

    out = {
        "since": since,
        "now": ts,
        "truncated": since < ts - retention,
        "new": _group(list(new.values())),
        "gone": _group(list(gone.values())),
        "ip_changed": _group(list(ips.values())),
        "reclassified": _group(list(reclass.values())),
    }
    out["total"] = sum(out[k]["count"] for k in ("new", "gone", "ip_changed", "reclassified"))
    return out
