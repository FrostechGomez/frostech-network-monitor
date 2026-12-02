"""UniFi Network: connected clients with their names.

* UniFi OS consoles (UDM, UDR, UCG, Cloud Key Gen2+; port 443):
  ``POST /api/auth/login`` then ``GET /proxy/network/api/s/<site>/stat/sta``.
* Classic Network application (port 8443): ``POST /api/login`` then
  ``GET /api/s/<site>/stat/sta``.

Use a local account (a read-only "View Only" admin is enough). The client
*name* is the label set in UniFi; ``hostname`` is what the device sent.
"""

from __future__ import annotations

from ..netutil import normalize_mac
from . import Conn, RouterClient, RouterError
from .http import Session


def parse(payload) -> list[RouterClient]:
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise RouterError("unexpected answer from UniFi")
    out = []
    for r in rows:
        mac = normalize_mac(r.get("mac") or "")
        if not mac:
            continue
        wired = r.get("is_wired")
        out.append(RouterClient(
            mac=mac, ip=r.get("ip") or r.get("last_ip"), hostname=r.get("hostname") or None,
            label=(r.get("name") or "").strip() or None,
            interface=None if wired is None else ("wired" if wired else "wifi"),
            ssid=r.get("essid") or None, active=True))
    return out


def fetch(conn: Conn) -> list[RouterClient]:
    port = conn.port or 443
    base = f"https://{conn.host}:{port}"
    site = conn.site or "default"
    creds = {"username": conn.username, "password": conn.password, "remember": False}
    s = Session(conn.timeout)
    if port == 8443:
        s.request("POST", base + "/api/login", json=creds)
        return parse(s.json("GET", f"{base}/api/s/{site}/stat/sta"))
    _, headers, _ = s.request("POST", base + "/api/auth/login", json=creds)
    if headers.get("x-csrf-token"):
        s.headers["X-CSRF-Token"] = headers["x-csrf-token"]
    return parse(s.json("GET", f"{base}/proxy/network/api/s/{site}/stat/sta"))
