"""OpenWrt over ubus JSON-RPC (what LuCI itself uses).

1. ``session.login`` with the router user (usually ``root``) gives a session id.
2. ``luci-rpc.getDHCPLeases`` lists the leases (host name, MAC, IP).
3. ``luci-rpc.getHostHints`` adds names of hosts with static leases or seen otherwise.

The user needs read access to ``luci-rpc`` (root has it; a restricted user can be
given it with an ACL in ``/usr/share/rpcd/acl.d``).
"""

from __future__ import annotations

from typing import Any

from ..netutil import normalize_mac
from . import Conn, RouterClient, RouterError
from .http import Session

NULL_SESSION = "00000000000000000000000000000000"


def _call(s: Session, url: str, sid: str, obj: str, method: str, args: dict | None = None) -> Any:
    body = {"jsonrpc": "2.0", "id": 1, "method": "call", "params": [sid, obj, method, args or {}]}
    res = s.json("POST", url, json=body)
    if not isinstance(res, dict):
        raise RouterError("unexpected answer from ubus")
    if "error" in res:
        raise RouterError(f"ubus error: {res['error'].get('message', res['error'])}")
    result = res.get("result") or []
    code = result[0] if result else -1
    if code == 6:
        raise RouterError("the router user cannot read luci-rpc (permission denied)")
    if code != 0:
        raise RouterError(f"ubus {obj}.{method} failed (code {code})")
    return result[1] if len(result) > 1 else {}


def parse(leases: dict, hints: dict) -> list[RouterClient]:
    out: dict[str, RouterClient] = {}
    for lease in (leases or {}).get("dhcp_leases") or []:
        mac = normalize_mac(lease.get("macaddr") or "")
        if mac:
            out[mac] = RouterClient(mac=mac, ip=lease.get("ipaddr"), hostname=lease.get("hostname") or None,
                                    active=True)
    for raw, hint in (hints or {}).items():
        mac = normalize_mac(raw)
        if not mac or not isinstance(hint, dict):
            continue
        name = hint.get("name") or None
        ips = hint.get("ipaddrs") or hint.get("ipv4") or []
        ip = ips[0] if isinstance(ips, list) and ips else None
        cur = out.get(mac)
        if cur is None:
            out[mac] = RouterClient(mac=mac, ip=ip, hostname=name)
        elif not cur.hostname and name:
            out[mac] = RouterClient(mac=mac, ip=cur.ip or ip, hostname=name, active=cur.active)
    return list(out.values())


def fetch(conn: Conn) -> list[RouterClient]:
    scheme = "https" if conn.port == 443 else "http"
    port = conn.port or 80
    url = f"{scheme}://{conn.host}:{port}/ubus"
    s = Session(conn.timeout)
    try:
        login = _call(s, url, NULL_SESSION, "session", "login",
                      {"username": conn.username or "root", "password": conn.password})
    except RouterError as exc:
        if "permission denied" in str(exc):          # ubus answers "access denied" to bad logins
            raise RouterError("the router rejected the user or password") from exc
        raise
    sid = login.get("ubus_rpc_session")
    if not sid:
        raise RouterError("the router rejected the user or password")
    leases = _call(s, url, sid, "luci-rpc", "getDHCPLeases")
    try:
        hints = _call(s, url, sid, "luci-rpc", "getHostHints")
    except RouterError:
        hints = {}
    return parse(leases, hints)
