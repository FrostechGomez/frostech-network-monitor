"""REST API (mounted under /api). See docs/04-api.md."""

from __future__ import annotations

import csv
import hmac
import io
import ipaddress
import json
import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .. import __version__
from .. import backups as backups_mod
from .. import changes as changes_mod
from .. import connections as connections_mod
from .. import devices as dev_ops
from .. import identify as identify_mod
from .. import merge as merge_ops
from .. import security
from .. import settings as settings_mod
from ..db import add_event, now, transaction
from ..dhcp import listener as dhcp_listener
from ..dhcp import store as dhcp_store
from ..netutil import list_interfaces
from ..ha.mqtt import MQTTError
from ..notify.smtp import EmailError
from ..notify.telegram import TelegramError
from ..router import RouterError
from ..router import store as router_store

router = APIRouter()
COOKIE = "fnm_session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


# --------------------------------------------------------------------------- deps
def ctx(request: Request):
    return request.app.state.ctx


def db(request: Request) -> sqlite3.Connection:
    return request.app.state.ctx.conn()


def _ip(value: str):
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError:
        return None


def _trusted(ip, proxies: tuple[str, ...]) -> bool:
    for p in proxies:
        try:
            if ip in ipaddress.ip_network(p, strict=False):
                return True
        except ValueError:
            continue
    return False


def client_ip(request: Request) -> str:
    """The address of whoever is on the other side, for rate limits and sessions.

    Behind a trusted reverse proxy it comes from X-Forwarded-For, read from the
    right: each proxy appends the address it saw, so the first one from the end
    that is not a trusted proxy is the client. Entries further left were written
    by the client itself and could say anything.
    """
    proxies = request.app.state.ctx.cfg.trusted_proxies
    ip = request.client.host if request.client else "unknown"
    peer = _ip(ip)
    if peer is not None and _trusted(peer, proxies):
        hops = [h for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
        for hop in reversed(hops):
            addr = _ip(hop)
            if addr is None:
                break                   # garbage: keep the last address we could trust
            ip = str(addr)
            if not _trusted(addr, proxies):
                break
    return ip[:64]


def current_user(request: Request, conn: sqlite3.Connection = Depends(db)) -> dict:
    session = security.get_session(conn, request.cookies.get(COOKIE))
    if session is None:
        raise HTTPException(401, "not_authenticated")
    if request.method not in SAFE_METHODS:
        if not security.csrf_valid(session, request.headers.get("x-csrf-token")):
            raise HTTPException(403, "csrf_failed")
    changes_mod.touch(conn, session["user_id"])
    return {"id": session["user_id"], "username": session["username"]}


def actor(user: dict) -> str:
    return f"user:{user['username']}"


def set_session_cookie(request: Request, response: Response, token: str) -> None:
    c = request.app.state.ctx.cfg
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=c.cookie_secure,
                        max_age=c.session_hours * 3600, path="/")


# --------------------------------------------------------------------------- health / setup
@router.get("/health")
def health(conn: sqlite3.Connection = Depends(db)):
    setup_required = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None
    return {"status": "ok", "version": __version__, "setup_required": setup_required}


class SetupIn(BaseModel):
    setup_code: str = Field(min_length=4, max_length=64)
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=1, max_length=256)
    language: Literal["es", "en"] = "es"


@router.post("/setup")
def setup(body: SetupIn, request: Request, response: Response, conn: sqlite3.Connection = Depends(db)):
    c = ctx(request)
    ip = client_ip(request)
    if security.login_blocked(conn, ip, "__setup__"):
        raise HTTPException(429, "too_many_attempts")
    if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        raise HTTPException(409, "already_configured")
    try:
        expected = c.cfg.setup_code_path.read_text().strip()
    except OSError:
        raise HTTPException(503, "setup_code_missing")
    if not hmac.compare_digest(expected.upper(), body.setup_code.strip().upper()):
        security.record_failure(conn, ip, "__setup__")
        raise HTTPException(403, "invalid_setup_code")
    problems = security.password_problems(body.password, body.username)
    if problems:
        raise HTTPException(422, {"password": problems})
    with transaction(conn):
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            raise HTTPException(409, "already_configured")
        uid = conn.execute(
            "INSERT INTO users(username, password_hash, created_at) VALUES (?, ?, ?)",
            (body.username, security.hash_password(body.password), now()),
        ).lastrowid
        settings_mod.update(conn, {"language": body.language})
        add_event(conn, "setup_completed", actor=f"user:{body.username}", notified=2)
    c.cfg.setup_code_path.unlink(missing_ok=True)
    token, csrf = security.create_session(conn, int(uid), c.cfg.session_hours, ip,
                                          request.headers.get("user-agent"))
    set_session_cookie(request, response, token)
    return {"username": body.username, "csrf_token": csrf}


# --------------------------------------------------------------------------- auth
class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, conn: sqlite3.Connection = Depends(db)):
    c = ctx(request)
    ip = client_ip(request)
    if security.login_blocked(conn, ip, body.username):
        raise HTTPException(429, "too_many_attempts")
    row = conn.execute("SELECT id, username, password_hash FROM users WHERE username=?",
                       (body.username,)).fetchone()
    if row is None:
        security.dummy_verify(body.password)
        ok = False
    else:
        ok = security.verify_password(body.password, row["password_hash"])
    if not ok:
        security.record_failure(conn, ip, body.username)
        add_event(conn, "login_failed", severity="warning", actor="system",
                  data={"ip": ip, "username": body.username[:64]}, notified=2)
        raise HTTPException(401, "invalid_credentials")
    security.clear_failures(conn, ip, body.username)
    conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (now(), row["id"]))
    token, csrf = security.create_session(conn, row["id"], c.cfg.session_hours, ip,
                                          request.headers.get("user-agent"))
    set_session_cookie(request, response, token)
    add_event(conn, "login", actor=f"user:{row['username']}", data={"ip": ip}, notified=2)
    return {"username": row["username"], "csrf_token": csrf}


@router.post("/auth/logout")
def logout(request: Request, response: Response, user: dict = Depends(current_user),
           conn: sqlite3.Connection = Depends(db)):
    security.delete_session(conn, request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me")
def me(request: Request, conn: sqlite3.Connection = Depends(db)):
    session = security.get_session(conn, request.cookies.get(COOKIE))
    if session is None:
        raise HTTPException(401, "not_authenticated")
    return {"username": session["username"], "csrf_token": session["csrf_token"]}


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


@router.post("/auth/password")
def change_password(body: PasswordIn, request: Request, response: Response,
                    user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    row = conn.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()
    if not security.verify_password(body.current_password, row["password_hash"]):
        raise HTTPException(403, "invalid_credentials")
    problems = security.password_problems(body.new_password, user["username"])
    if problems:
        raise HTTPException(422, {"password": problems})
    with transaction(conn):
        conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                     (security.hash_password(body.new_password), user["id"]))
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
        add_event(conn, "password_changed", actor=actor(user), notified=2)
    c = ctx(request)
    token, csrf = security.create_session(conn, user["id"], c.cfg.session_hours, client_ip(request),
                                          request.headers.get("user-agent"))
    set_session_cookie(request, response, token)
    return {"csrf_token": csrf}


# --------------------------------------------------------------------------- overview & stats
def scanner_status(conn: sqlite3.Connection) -> dict[str, Any]:
    s = dict(conn.execute("SELECT * FROM scanner_state WHERE id=1").fetchone())
    s["alive"] = bool(s["heartbeat_at"]) and now() - s["heartbeat_at"] < 180 and s["status"] != "stopped"
    s["pending_request"] = conn.execute(
        "SELECT 1 FROM scan_requests WHERE picked_at IS NULL LIMIT 1").fetchone() is not None
    s["simulation"] = bool(s["simulation"])
    return s


def dhcp_status(conn: sqlite3.Connection) -> dict[str, Any]:
    s = dhcp_listener.get_state(conn)
    s["alive"] = bool(s.get("heartbeat_at")) and now() - s["heartbeat_at"] < 180 \
        and s.get("status") not in ("stopped", None)
    s["clients"] = conn.execute("SELECT COUNT(*) FROM dhcp_clients").fetchone()[0]
    s["with_os"] = conn.execute("SELECT COUNT(*) FROM devices WHERE os IS NOT NULL").fetchone()[0]
    return s


def resolver_status(conn: sqlite3.Connection) -> dict[str, Any]:
    s = dict(conn.execute("SELECT * FROM resolver_state WHERE id=1").fetchone())
    s["alive"] = bool(s["heartbeat_at"]) and now() - s["heartbeat_at"] < 180 and s["status"] != "stopped"
    try:
        s["sources"] = json.loads(s["sources"] or "[]")
    except ValueError:
        s["sources"] = []
    s["named_devices"] = conn.execute(
        "SELECT COUNT(*) FROM devices WHERE hostname IS NOT NULL").fetchone()[0]
    return s


@router.post("/names/refresh", status_code=202)
def refresh_names(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """Ask fnm-names to look every device up again on its next cycle."""
    conn.execute("UPDATE devices SET names_checked_at=NULL")
    return {"queued": True}


def event_rows(conn: sqlite3.Connection, where: str = "", params: tuple = (), limit: int = 50) -> list[dict]:
    rows = conn.execute(
        "SELECT e.id, e.ts, e.type, e.severity, e.device_id, e.actor, e.data,"
        " d.name AS device_name, d.hostname AS device_hostname, d.mac AS device_mac, d.ip AS device_ip, d.vendor AS device_vendor,"
        " d.category AS device_category"
        f" FROM events e LEFT JOIN devices d ON d.id=e.device_id {where}"
        " ORDER BY e.id DESC LIMIT ?",
        (*params, limit),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["data"] = json.loads(d["data"] or "{}")
        except ValueError:
            d["data"] = {}
        out.append(d)
    return out


@router.get("/overview")
def overview(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    ts = now()
    summary = dev_ops.summary(conn)
    summary["seen_24h"] = conn.execute(
        "SELECT COUNT(*) FROM devices WHERE last_seen>=?", (ts - 86400,)).fetchone()[0]
    summary["new_24h"] = conn.execute(
        "SELECT COUNT(*) FROM devices WHERE first_seen>=?", (ts - 86400,)).fetchone()[0]
    categories = [dict(r) for r in conn.execute(
        "SELECT category, COUNT(*) AS count FROM devices GROUP BY category ORDER BY count DESC")]
    last_scan = conn.execute(
        "SELECT * FROM scan_runs WHERE status!='running' ORDER BY id DESC LIMIT 1").fetchone()
    scans_24h = conn.execute(
        "SELECT COUNT(*) total, SUM(status='ok') ok FROM scan_runs WHERE started_at>=?",
        (ts - 86400,)).fetchone()
    return {
        "summary": summary,
        "categories": categories,
        "scanner": scanner_status(conn),
        "last_scan": dict(last_scan) if last_scan else None,
        "scans_24h": {"total": scans_24h["total"] or 0, "ok": scans_24h["ok"] or 0},
        "recent_events": event_rows(
            conn, "WHERE e.type NOT IN ('login','baseline_device','service_stopped')", limit=12),
    }


@router.get("/changes")
def get_changes(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    row = conn.execute("SELECT visit_since FROM users WHERE id=?", (user["id"],)).fetchone()
    since = row["visit_since"] if row and row["visit_since"] is not None else now()
    return changes_mod.since_last_visit(conn, since, own_actor=actor(user))


@router.post("/changes/ack")
def acknowledge_changes(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    return {"since": changes_mod.acknowledge(conn, user["id"])}


RANGES = {"24h": (86400, 1800), "7d": (7 * 86400, 3 * 3600), "30d": (30 * 86400, 12 * 3600)}


@router.get("/stats/activity")
def activity(period: Literal["24h", "7d", "30d"] = Query("24h", alias="range"), user: dict = Depends(current_user),
             conn: sqlite3.Connection = Depends(db)):
    span, bucket = RANGES[period]
    ts = now()
    start = (ts - span) // bucket * bucket
    buckets = list(range(start, ts + 1, bucket))
    online = {b: None for b in buckets}
    for r in conn.execute(
        "SELECT (started_at/?)*? AS b, ROUND(AVG(devices_found),1) avg, MAX(devices_found) mx"
        " FROM scan_runs WHERE status='ok' AND started_at>=? GROUP BY b",
        (bucket, bucket, start),
    ):
        online[r["b"]] = r["avg"]
    ev_types = ("device_new", "device_offline", "device_returned", "ip_changed", "scan_error")
    events = {t: {b: 0 for b in buckets} for t in ev_types}
    for r in conn.execute(
        "SELECT (ts/?)*? AS b, type, COUNT(*) c FROM events WHERE ts>=? AND type IN"
        " (?,?,?,?,?) GROUP BY b, type",
        (bucket, bucket, start, *ev_types),
    ):
        if r["b"] in events[r["type"]]:
            events[r["type"]][r["b"]] = r["c"]
    return {
        "range": period, "bucket_seconds": bucket, "buckets": buckets,
        "online": [online[b] for b in buckets],
        "events": {t: [events[t][b] for b in buckets] for t in ev_types},
    }


# --------------------------------------------------------------------------- devices
SORTABLE = {"name", "hostname", "model", "ip", "mac", "vendor", "category", "owner", "first_seen", "last_seen",
            "presence", "trust"}


def _ip_key(ip: str | None):
    try:
        return (0, int(ipaddress.IPv4Address(ip or "")))
    except ValueError:
        return (1, 0)


def _query_devices(conn, q, trust, presence, category, random_mac, sort, order) -> list[dict]:
    where, params = [], []
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where.append("(name LIKE ? ESCAPE '\\' OR ip LIKE ? ESCAPE '\\' OR mac LIKE ? ESCAPE '\\'"
                     " OR vendor LIKE ? ESCAPE '\\' OR owner LIKE ? ESCAPE '\\' OR notes LIKE ? ESCAPE '\\'"
                     " OR hostname LIKE ? ESCAPE '\\' OR model LIKE ? ESCAPE '\\'"
                     " OR id IN (SELECT device_id FROM device_macs WHERE mac LIKE ? ESCAPE '\\'))")
        params += [like] * 9
    if trust:
        where.append("trust=?"); params.append(trust)
    if presence:
        where.append("presence=?"); params.append(presence)
    if category:
        where.append("category=?"); params.append(category)
    if random_mac is not None:
        where.append("is_random_mac=?"); params.append(int(random_mac))
    sql = "SELECT * FROM devices" + (" WHERE " + " AND ".join(where) if where else "")
    rows = [dict(r) for r in conn.execute(sql, params)]
    reverse = order == "desc"
    if sort == "ip":
        rows.sort(key=lambda d: _ip_key(d["ip"]), reverse=reverse)
    else:
        rows.sort(key=lambda d: (d[sort] is None, str(d[sort]).lower() if isinstance(d[sort], str) else (d[sort] or 0)),
                  reverse=reverse)
    return rows


@router.get("/devices")
def list_devices(
    q: str | None = Query(None, max_length=100),
    trust: Literal["pending", "approved", "suspicious"] | None = None,
    presence: Literal["online", "offline", "unknown"] | None = None,
    category: str | None = Query(None, max_length=32),
    random_mac: bool | None = None,
    sort: str = Query("last_seen"),
    order: Literal["asc", "desc"] = "desc",
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    if sort not in SORTABLE:
        raise HTTPException(422, "invalid_sort")
    rows = _query_devices(conn, q, trust, presence, category, random_mac, sort, order)
    return {"total": len(rows), "items": rows[offset:offset + limit]}


CSV_FIELDS = ["id", "name", "hostname", "hostname_source", "ip", "mac", "vendor", "manufacturer", "model", "os",
              "category", "category_source", "owner", "icon", "notes", "trust",
              "presence", "is_random_mac", "first_seen", "last_seen"]


def _csv_safe(v: Any) -> Any:
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


@router.get("/devices/export")
def export_devices(format: Literal["csv", "json"] = "csv", user: dict = Depends(current_user),
                   conn: sqlite3.Connection = Depends(db)):
    rows = _query_devices(conn, None, None, None, None, None, "ip", "asc")
    stamp = now()
    if format == "json":
        body = json.dumps({"exported_at": stamp, "version": __version__, "devices": rows},
                          ensure_ascii=False, indent=2)
        return Response(body, media_type="application/json", headers={
            "Content-Disposition": f'attachment; filename="fnm-devices-{stamp}.json"'})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: _csv_safe(r.get(k)) for k in CSV_FIELDS})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="fnm-devices-{stamp}.csv"'})


@router.get("/devices/{device_id}")
def get_device(device_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    dev = dev_ops.get(conn, device_id)
    if dev is None:
        raise HTTPException(404, "device_not_found")
    dev["ip_history"] = [dict(r) for r in conn.execute(
        "SELECT ip, first_seen, last_seen FROM ip_history WHERE device_id=? ORDER BY last_seen DESC LIMIT 50",
        (device_id,))]
    dev["hostnames"] = [dict(r) for r in conn.execute(
        "SELECT source, name, first_seen, last_seen FROM device_names WHERE device_id=?"
        " ORDER BY CASE source WHEN 'router' THEN 0 WHEN 'dhcp' THEN 1 WHEN 'mdns' THEN 2"
        " WHEN 'netbios' THEN 3 ELSE 4 END",
        (device_id,))]
    dev["services"] = [dict(r) for r in conn.execute(
        "SELECT source, type, name, last_seen FROM device_services WHERE device_id=?"
        " ORDER BY source, type", (device_id,))]
    dev["macs"] = merge_ops.other_macs(conn, device_id)
    dev["dhcp"] = dhcp_store.for_device(conn, device_id)
    dev["router"] = router_store.for_device(conn, device_id)
    dev["duplicates"] = merge_ops.suggest(conn, device_id)
    dev["events"] = event_rows(conn, "WHERE e.device_id=?", (device_id,), limit=100)
    return dev


@router.get("/devices/{device_id}/connections")
def device_connections(device_id: int, days: int = Query(30, ge=1, le=3650),
                       user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """When the device was on the network over the last ``days`` days."""
    out = connections_mod.history(conn, device_id, days)
    if out is None:
        raise HTTPException(404, "device_not_found")
    return out


@router.get("/duplicates")
def list_duplicates(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """Merge suggestions for devices still pending review."""
    items = []
    for r in conn.execute("SELECT id FROM devices WHERE trust='pending' AND hostname IS NOT NULL"
                          " ORDER BY first_seen DESC LIMIT 200"):
        cands = merge_ops.suggest(conn, r["id"])
        if cands:
            items.append({"device_id": r["id"], "candidates": cands})
    return {"items": items}


@router.get("/devices/{device_id}/duplicates")
def device_duplicates(device_id: int, user: dict = Depends(current_user),
                      conn: sqlite3.Connection = Depends(db)):
    if dev_ops.get(conn, device_id) is None:
        raise HTTPException(404, "device_not_found")
    return {"items": merge_ops.suggest(conn, device_id)}


# --------------------------------------------------------------------------- identify
@router.get("/identify")
def identify_pending(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """Pending devices with every clue and FNM's guess, the surest first."""
    return {"items": identify_mod.pending(conn)}


def _queue_scan(conn: sqlite3.Connection, username: str) -> bool:
    """Queue a manual scan unless one is already waiting. True if this call queued it."""
    with transaction(conn):
        if conn.execute("SELECT 1 FROM scan_requests WHERE picked_at IS NULL").fetchone():
            return False
        conn.execute("INSERT INTO scan_requests(requested_at, requested_by) VALUES (?, ?)",
                     (now(), username))
    return True


@router.post("/identify/watch")
def identify_watch_start(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """Remember who answered the last scan; then unplug a device and see which one went."""
    try:
        with transaction(conn):
            state = identify_mod.start_watch(conn, user["username"])
    except LookupError as exc:
        raise HTTPException(409, str(exc))
    return state


@router.get("/identify/watch")
def identify_watch(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    return identify_mod.watch_status(conn)


@router.post("/identify/watch/scan", status_code=202)
def identify_watch_scan(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    """Scan again now (while the finder is open, so the answer comes in seconds)."""
    if not identify_mod.watch_status(conn).get("active"):
        raise HTTPException(409, "no_watch")
    return {"queued": _queue_scan(conn, user["username"])}


@router.delete("/identify/watch")
def identify_watch_stop(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    identify_mod.stop_watch(conn)
    return {"ok": True}


class MergeIn(BaseModel):
    source_id: int


@router.post("/devices/{device_id}/merge")
def merge_device(device_id: int, body: MergeIn, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    """Merge ``source_id`` into ``device_id`` (which is kept). Cannot be undone."""
    try:
        return merge_ops.merge(conn, device_id, body.source_id, actor(user))
    except merge_ops.MergeError as exc:
        raise HTTPException(404 if str(exc) == "device_not_found" else 422, str(exc))


class DeviceUpdate(BaseModel):
    name: str | None = Field(None, max_length=64)
    category: str | None = Field(None, max_length=32)
    owner: str | None = Field(None, max_length=64)
    icon: str | None = Field(None, max_length=32, pattern=r"^[a-z0-9_-]+$")
    notes: str | None = Field(None, max_length=2000)
    notify: Literal["default", "all", "none"] | None = None
    trust: Literal["pending", "approved", "suspicious"] | None = None
    ha_publish: Literal["default", "yes", "no"] | None = None


@router.patch("/devices/{device_id}")
def update_device(device_id: int, body: DeviceUpdate, user: dict = Depends(current_user),
                  conn: sqlite3.Connection = Depends(db)):
    changes = body.model_dump(exclude_unset=True)
    trust = changes.pop("trust", None)
    ha = changes.pop("ha_publish", None)
    try:
        dev = dev_ops.update(conn, device_id, changes, actor(user)) if changes else dev_ops.get(conn, device_id)
        if dev is not None and trust:
            dev = dev_ops.set_trust(conn, device_id, trust, actor(user))
        if dev is not None and ha:
            dev = dev_ops.set_ha_publish(conn, device_id, {"default": None, "yes": 1, "no": 0}[ha],
                                         actor(user))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if dev is None:
        raise HTTPException(404, "device_not_found")
    return dev


class BulkTrust(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    trust: Literal["pending", "approved", "suspicious"]


@router.post("/devices/bulk/trust")
def bulk_trust(body: BulkTrust, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    updated = sum(1 for i in body.ids if dev_ops.set_trust(conn, i, body.trust, actor(user)))
    return {"updated": updated}


@router.delete("/devices/{device_id}")
def delete_device(device_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    if not dev_ops.delete(conn, device_id, actor(user)):
        raise HTTPException(404, "device_not_found")
    return {"ok": True}


@router.get("/meta")
def meta(user: dict = Depends(current_user)):
    return {"categories": dev_ops.CATEGORIES, "trust": dev_ops.TRUST, "notify": dev_ops.NOTIFY,
            "notifiable_events": settings_mod.NOTIFIABLE_EVENTS, "version": __version__}


# --------------------------------------------------------------------------- events
@router.get("/events")
def list_events(
    type: str | None = Query(None, max_length=400, pattern=r"^[a-z_,]+$"),
    severity: Literal["info", "notice", "warning", "error"] | None = None,
    device_id: int | None = None,
    before_id: int | None = None,
    limit: int = Query(50, ge=1, le=200),
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    where, params = [], []
    if type:
        types = [t for t in type.split(",") if t][:24]
        where.append(f"e.type IN ({','.join('?' * len(types))})"); params += types
    else:
        where.append("e.type != 'baseline_device'")
    if severity:
        where.append("e.severity=?"); params.append(severity)
    if device_id is not None:
        where.append("e.device_id=?"); params.append(device_id)
    if before_id is not None:
        where.append("e.id<?"); params.append(before_id)
    clause = "WHERE " + " AND ".join(where) if where else ""
    items = event_rows(conn, clause, tuple(params), limit=limit)
    return {"items": items, "next_before_id": items[-1]["id"] if len(items) == limit else None}


# --------------------------------------------------------------------------- scans
@router.get("/scanner")
def get_scanner(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    return scanner_status(conn)


@router.get("/scans")
def list_scans(limit: int = Query(50, ge=1, le=500), user: dict = Depends(current_user),
               conn: sqlite3.Connection = Depends(db)):
    return {"items": [dict(r) for r in conn.execute(
        "SELECT * FROM scan_runs ORDER BY id DESC LIMIT ?", (limit,))]}


@router.post("/scans", status_code=202)
def request_scan(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    queued = _queue_scan(conn, user["username"])
    return {"queued": True, "already_pending": not queued}


# --------------------------------------------------------------------------- settings
@router.get("/settings")
def get_settings(request: Request, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    c = ctx(request)
    return {
        "settings": settings_mod.get_all(conn),
        "secrets": c.secrets.status(),
        "interfaces": [i.__dict__ for i in list_interfaces()],
        "notifier_errors": c.notifier.last_error,
        "resolver": resolver_status(conn),
        "dhcp": dhcp_status(conn),
        "ha": c.ha.status(),
        "router": c.router.status(),
        "backups": backups_mod.status(conn, c.cfg.backup_dir, c.cfg.backup_pull_file),
        "simulation": c.cfg.simulation,
        "version": __version__,
    }


@router.get("/backups")
def get_backups(request: Request, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    c = ctx(request)
    return backups_mod.status(conn, c.cfg.backup_dir, c.cfg.backup_pull_file)


@router.put("/settings")
def put_settings(changes: dict[str, Any], request: Request, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    changes.pop("baseline_done", None)  # internal
    try:
        with transaction(conn):
            applied = settings_mod.update(conn, changes)
            if applied:
                add_event(conn, "settings_changed", actor=actor(user),
                          data={"keys": sorted(applied)}, notified=2)
    except settings_mod.SettingsError as exc:
        raise HTTPException(422, str(exc))
    if any(k.startswith("ha_") for k in applied):
        ctx(request).ha.wake()
    if any(k.startswith("router_") for k in applied):
        ctx(request).router.wake()
    return {"settings": settings_mod.get_all(conn), "changed": sorted(applied)}


class SecretsIn(BaseModel):
    telegram_bot_token: str | None = Field(None, max_length=200, pattern=r"^$|^[0-9]{5,15}:[A-Za-z0-9_-]{20,80}$")
    smtp_password: str | None = Field(None, max_length=256)
    mqtt_password: str | None = Field(None, max_length=256)
    router_password: str | None = Field(None, max_length=256)


@router.put("/settings/secrets")
def put_secrets(body: SecretsIn, request: Request, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    c = ctx(request)
    for key, value in body.model_dump(exclude_unset=True).items():
        c.secrets.set(key, value or None)
        add_event(conn, "secret_changed", actor=actor(user),
                  data={"key": key, "configured": bool(value)}, notified=2)
    c.ha.wake()
    c.router.wake()
    return {"secrets": c.secrets.status()}


@router.post("/ha/test")
def test_home_assistant(request: Request, user: dict = Depends(current_user)):
    """Connect to the MQTT broker once with the saved settings."""
    try:
        ctx(request).ha.test()
    except (MQTTError, OSError) as exc:
        raise HTTPException(502, str(exc) or exc.__class__.__name__)
    return {"ok": True}


@router.post("/router/test")
def test_router(request: Request, user: dict = Depends(current_user)):
    """Read the router's client list once with the saved settings (nothing is stored)."""
    try:
        return ctx(request).router.test()
    except RouterError as exc:
        raise HTTPException(502, str(exc))


@router.post("/notifications/test/{channel}")
def test_notification(channel: Literal["telegram", "email"], request: Request,
                      user: dict = Depends(current_user)):
    try:
        ctx(request).notifier.send_test(channel)
    except (TelegramError, EmailError) as exc:
        raise HTTPException(502, str(exc))
    return {"ok": True}


@router.post("/baseline/reset")
def reset_baseline(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    with transaction(conn):
        settings_mod.update(conn, {"baseline_done": False})
        add_event(conn, "baseline_reset", actor=actor(user), notified=2)
    return {"ok": True}
