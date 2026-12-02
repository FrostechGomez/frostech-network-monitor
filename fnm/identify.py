"""What FNM knows about each device and what it thinks the device is.

Powers the «Identificar» screen:

- :func:`describe` gathers every clue (names from each source, model, vendor,
  system heard over DHCP, web page, announced services, private MAC) and turns
  the classifier's answer into a guess with a confidence level that says how
  much to trust it.
- The *disconnect finder* (:func:`start_watch`, :func:`watch_status`) answers
  «which of these is my printer?»: FNM remembers which devices answered the
  last scan, the person unplugs (or turns off) the device, and every scan
  after that shows which remembered device stopped answering. Plugging one in
  works the other way round: it shows up as *appeared*.

Pure reads apart from the watch state in ``meta``; nothing is sent on the network.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from .classify import WEAK_MDNS, classify
from .db import now
from .names import store as names_store
from .names.clean import is_generic
from .router import store as router_store

WATCH_KEY = "identify_watch"
WATCH_TTL = 15 * 60          # a forgotten watch stops on its own

# How far each kind of evidence can be trusted (see fnm.classify for the order).
HIGH, MEDIUM, LOW, NONE = "high", "medium", "low", "none"
RANK = {HIGH: 0, MEDIUM: 1, LOW: 2, NONE: 3}


def _confidence(kind: str, value: str) -> str:
    if kind in ("model", "upnp", "web"):
        return HIGH
    if kind == "mdns":
        return MEDIUM if value in WEAK_MDNS else HIGH
    if kind == "hostname":
        return MEDIUM if is_generic(value) else HIGH
    if kind == "vendor":
        return MEDIUM
    return LOW                                  # os: an Android TV box also says "android"


def _brand(dev) -> str | None:
    if dev["manufacturer"]:
        return dev["manufacturer"]
    if dev["vendor"]:
        return dev["vendor"]
    if dev["os"] and dev["os"].startswith("Apple"):
        return "Apple"
    return None


def guess(conn: sqlite3.Connection, dev) -> dict[str, Any]:
    """Best guess of what the device is, with how sure FNM is about it."""
    brand = _brand(dev)
    if dev["category_source"] == "user":
        return {"category": dev["category"], "kind": "user", "value": None,
                "confidence": HIGH, "brand": brand}
    g = classify(names_store.evidence(conn, dev["id"], dev))
    if g is not None:
        kind, _, value = g.reason.partition(":")
        return {"category": g.category, "kind": kind, "value": value,
                "confidence": _confidence(kind, value), "brand": brand}
    if dev["is_random_mac"]:
        # Private MACs are a phone/tablet/laptop feature: a hint, not an answer.
        return {"category": None, "kind": "private_mac", "value": None, "confidence": LOW, "brand": brand}
    return {"category": None, "kind": None, "value": None, "confidence": LOW if brand else NONE,
            "brand": brand}


def clues(conn: sqlite3.Connection, dev) -> list[dict[str, Any]]:
    """Every piece of evidence, most telling first. Values are shown as they are."""
    out: list[dict[str, Any]] = []
    for r in conn.execute("SELECT source, name FROM device_names WHERE device_id=?"
                          " ORDER BY CASE source WHEN 'router' THEN 0 WHEN 'mdns' THEN 1 WHEN 'dhcp' THEN 2"
                          " WHEN 'netbios' THEN 3 ELSE 4 END", (dev["id"],)):
        out.append({"kind": "name", "source": r["source"], "value": r["name"]})
    if dev["model"]:
        out.append({"kind": "model", "value": dev["model"]})
    if dev["web_title"] or dev["web_server"]:
        out.append({"kind": "web", "value": dev["web_title"] or dev["web_server"],
                    "port": dev["web_port"]})
    for r in conn.execute("SELECT source, type FROM device_services WHERE device_id=?"
                          " ORDER BY source, type", (dev["id"],)):
        out.append({"kind": "service", "source": r["source"], "value": r["type"]})
    if dev["manufacturer"] and dev["manufacturer"] != dev["vendor"]:
        out.append({"kind": "manufacturer", "value": dev["manufacturer"]})
    if dev["vendor"]:
        out.append({"kind": "vendor", "value": dev["vendor"]})
    if dev["os"]:
        out.append({"kind": "os", "value": dev["os"]})
    r = router_store.for_device(conn, dev["id"])
    if r and (r["interface"] or r["ssid"]):
        out.append({"kind": "connection", "value": r["interface"] or "wifi", "ssid": r["ssid"]})
    if dev["is_random_mac"]:
        out.append({"kind": "private_mac", "value": None})
    return out


def describe(conn: sqlite3.Connection, dev) -> dict[str, Any]:
    d = dict(dev)
    d["guess"] = guess(conn, dev)
    d["clues"] = clues(conn, dev)
    return d


def pending(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Devices still to review, the ones FNM is surest about first."""
    rows = conn.execute("SELECT * FROM devices WHERE trust='pending' ORDER BY first_seen DESC").fetchall()
    items = [describe(conn, r) for r in rows]
    items.sort(key=lambda d: RANK[d["guess"]["confidence"]])       # stable: newest first within a level
    return items


# --------------------------------------------------------------------------- disconnect finder
def _last_ok_scan(conn: sqlite3.Connection):
    return conn.execute("SELECT id, started_at, finished_at FROM scan_runs WHERE status='ok'"
                        " ORDER BY id DESC LIMIT 1").fetchone()


def _get_watch(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (WATCH_KEY,)).fetchone()
    try:
        return json.loads(row["value"]) if row else None
    except ValueError:
        return None


def start_watch(conn: sqlite3.Connection, user: str, ts: int | None = None) -> dict[str, Any]:
    """Remember who answered the last scan. Needs at least one finished scan."""
    ts = ts or now()
    last = _last_ok_scan(conn)
    if last is None:
        raise LookupError("no_scan_yet")
    ids = [r["id"] for r in conn.execute(
        "SELECT id FROM devices WHERE last_seen>=? ORDER BY id", (last["started_at"],))]
    state = {"started_at": ts, "by": user, "baseline_scan": last["id"], "ids": ids}
    conn.execute("INSERT INTO meta(key, value) VALUES (?, ?)"
                 " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (WATCH_KEY, json.dumps(state)))
    return watch_status(conn, ts)


def stop_watch(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM meta WHERE key=?", (WATCH_KEY,))


def _brief(row, missed: int | None = None) -> dict[str, Any]:
    d = {k: row[k] for k in ("id", "name", "hostname", "ip", "mac", "vendor", "model", "web_title",
                             "category", "trust", "presence", "is_random_mac", "last_seen")}
    if missed is not None:
        d["missed"] = missed
    return d


def watch_status(conn: sqlite3.Connection, ts: int | None = None) -> dict[str, Any]:
    """Who stopped answering (and who appeared) in the scans since the watch began.

    ``missed`` counts the scans since then that a remembered device did not answer,
    all of them in a row up to the latest: phones that doze can miss one scan, a
    device that was unplugged misses every one.
    """
    ts = ts or now()
    w = _get_watch(conn)
    if w is None:
        return {"active": False}
    if ts - w["started_at"] > WATCH_TTL:
        stop_watch(conn)
        return {"active": False, "expired": True}
    runs = [r["started_at"] for r in conn.execute(
        "SELECT started_at FROM scan_runs WHERE status='ok' AND id>? ORDER BY id",
        (w["baseline_scan"],))]
    out: dict[str, Any] = {"active": True, "started_at": w["started_at"], "watched": len(w["ids"]),
                           "scans": len(runs), "gone": [], "appeared": []}
    if not runs:
        return out
    latest = runs[-1]
    known = set(w["ids"])
    if known:
        marks = ",".join("?" * len(known))
        for r in conn.execute(f"SELECT * FROM devices WHERE id IN ({marks}) AND last_seen<?",
                              (*known, latest)):
            missed = sum(1 for s in runs if s > r["last_seen"])
            out["gone"].append(_brief(r, missed))
    for r in conn.execute("SELECT * FROM devices WHERE last_seen>=? ORDER BY first_seen DESC", (latest,)):
        if r["id"] not in known:
            out["appeared"].append(_brief(r))
    out["gone"].sort(key=lambda d: (-d["missed"], d["id"]))
    return out
