"""Device inventory operations shared by the REST API and the Telegram bot."""

from __future__ import annotations

import sqlite3
from typing import Any

from .db import add_event, now, transaction

CATEGORIES = (
    "unknown", "router", "access_point", "switch", "server", "nas", "computer", "laptop",
    "phone", "tablet", "tv", "media", "console", "printer", "camera", "iot", "smart_home",
    "speaker", "wearable", "vm", "other",
)
TRUST = ("pending", "approved", "suspicious")
NOTIFY = ("default", "all", "none")
EDITABLE = {"name": 64, "category": 32, "owner": 64, "icon": 32, "notes": 2000, "notify": 16}


def get(conn: sqlite3.Connection, device_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
    return dict(row) if row else None


def set_trust(conn: sqlite3.Connection, device_id: int, trust: str, actor: str) -> dict | None:
    if trust not in TRUST:
        raise ValueError("invalid trust")
    with transaction(conn):
        dev = get(conn, device_id)
        if dev is None:
            return None
        if dev["trust"] != trust:
            conn.execute("UPDATE devices SET trust=?, updated_at=? WHERE id=?",
                         (trust, now(), device_id))
            add_event(conn, "trust_changed", device_id=device_id, actor=actor,
                      data={"from": dev["trust"], "to": trust}, notified=2)
            dev["trust"] = trust
    return dev


def update(conn: sqlite3.Connection, device_id: int, changes: dict[str, Any], actor: str) -> dict | None:
    clean: dict[str, Any] = {}
    for key, value in changes.items():
        if key not in EDITABLE:
            raise ValueError(f"field not editable: {key}")
        if value is not None:
            if not isinstance(value, str):
                raise ValueError(f"invalid {key}")
            value = value.strip()
            if len(value) > EDITABLE[key]:
                raise ValueError(f"{key} too long")
            if value == "" and key in ("name", "owner", "notes"):
                value = None
        if key == "category" and value not in CATEGORIES:
            raise ValueError("invalid category")
        if key == "notify" and value not in NOTIFY:
            raise ValueError("invalid notify")
        if key in ("category", "icon", "notify") and value is None:
            raise ValueError(f"{key} is required")
        clean[key] = value
    with transaction(conn):
        dev = get(conn, device_id)
        if dev is None:
            return None
        diff = {k: {"from": dev[k], "to": v} for k, v in clean.items() if dev[k] != v}
        if diff:
            sets = ", ".join(f"{k}=?" for k in diff)  # keys come from the EDITABLE whitelist
            conn.execute(f"UPDATE devices SET {sets}, updated_at=? WHERE id=?",
                         (*[clean[k] for k in diff], now(), device_id))
            if "category" in diff:
                # A person chose it: automatic classification stays away from now on,
                # unless they put it back to "unknown".
                source = None if clean["category"] == "unknown" else "user"
                conn.execute("UPDATE devices SET category_source=?, category_reason=NULL WHERE id=?",
                             (source, device_id))
                dev["category_source"], dev["category_reason"] = source, None
            add_event(conn, "device_updated", device_id=device_id, actor=actor,
                      data={"changes": {k: v for k, v in diff.items() if k != "notes"},
                            "notes_changed": "notes" in diff}, notified=2)
            dev.update(clean)
    return dev


def set_ha_publish(conn: sqlite3.Connection, device_id: int, value: int | None, actor: str) -> dict | None:
    """Home Assistant override: ``None`` follows the global rule, 1 always, 0 never."""
    with transaction(conn):
        dev = get(conn, device_id)
        if dev is None:
            return None
        if dev["ha_publish"] != value:
            conn.execute("UPDATE devices SET ha_publish=?, updated_at=? WHERE id=?",
                         (value, now(), device_id))
            add_event(conn, "device_updated", device_id=device_id, actor=actor, notified=2,
                      data={"changes": {"ha_publish": {"from": dev["ha_publish"], "to": value}},
                            "notes_changed": False})
            dev["ha_publish"] = value
    return dev


def delete(conn: sqlite3.Connection, device_id: int, actor: str) -> bool:
    with transaction(conn):
        dev = get(conn, device_id)
        if dev is None:
            return False
        conn.execute("DELETE FROM devices WHERE id=?", (device_id,))
        add_event(conn, "device_deleted", actor=actor,
                  data={"mac": dev["mac"], "name": dev["name"], "ip": dev["ip"]}, notified=2)
    return True


def summary(conn: sqlite3.Connection) -> dict[str, int]:
    row = conn.execute(
        "SELECT COUNT(*) total,"
        " SUM(presence='online') online, SUM(presence='offline') offline,"
        " SUM(trust='pending') pending, SUM(trust='approved') approved,"
        " SUM(trust='suspicious') suspicious, SUM(is_random_mac=1) random_mac"
        " FROM devices"
    ).fetchone()
    return {k: int(row[k] or 0) for k in row.keys()}
