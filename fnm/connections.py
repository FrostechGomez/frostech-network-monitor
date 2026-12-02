"""Connection history: when each device was on the network.

Stretches are kept in ``connections`` by :mod:`fnm.engine` (opened when a device
appears or comes back, closed at its last answer when it goes offline). An
open stretch ends, so far, at ``devices.last_seen``. Times have the resolution
of the scan interval.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from .db import now


def history(conn: sqlite3.Connection, device_id: int, days: int = 30,
            ts: int | None = None) -> dict[str, Any] | None:
    """Stretches overlapping the last ``days`` days, newest first, clipped to the window."""
    ts = ts or now()
    dev = conn.execute("SELECT last_seen, presence FROM devices WHERE id=?", (device_id,)).fetchone()
    if dev is None:
        return None
    since = ts - days * 86400
    rows = conn.execute(
        "SELECT started_at, ended_at FROM connections WHERE device_id=?"
        " AND (ended_at IS NULL OR ended_at >= ?) ORDER BY started_at DESC", (device_id, since)).fetchall()
    items, total = [], 0
    for r in rows:
        is_open = r["ended_at"] is None
        end = int(dev["last_seen"]) if is_open else int(r["ended_at"])
        start = max(int(r["started_at"]), since)
        end = max(end, start)
        total += end - start
        items.append({"started_at": int(r["started_at"]), "ended_at": None if is_open else end,
                      "until": end, "open": is_open, "seconds": end - int(r["started_at"])})
    return {"since": since, "now": ts, "days": days, "items": items, "count": len(items),
            "online_seconds": total, "presence": dev["presence"]}
