"""MikroTik RouterOS v7 REST API.

``GET /rest/ip/dhcp-server/lease`` with basic authentication (the ``www-ssl``
or ``www`` service must be enabled). A lease's *comment* is the label someone
gave the device; ``host-name`` is what the device sent. A read-only group user
is enough.
"""

from __future__ import annotations

from ..netutil import normalize_mac
from . import Conn, RouterClient, RouterError
from .http import Session


def parse(leases: list) -> list[RouterClient]:
    if not isinstance(leases, list):
        raise RouterError("unexpected answer from RouterOS")
    out = []
    for lease in leases:
        mac = normalize_mac(lease.get("mac-address") or lease.get("active-mac-address") or "")
        if not mac:
            continue
        out.append(RouterClient(
            mac=mac, ip=lease.get("active-address") or lease.get("address"),
            hostname=lease.get("host-name") or None, label=(lease.get("comment") or "").strip() or None,
            active=lease.get("status") == "bound"))
    return out


def fetch(conn: Conn) -> list[RouterClient]:
    scheme = "http" if conn.port == 80 else "https"
    port = conn.port or 443
    s = Session(conn.timeout, basic=(conn.username or "admin", conn.password))
    return parse(s.json("GET", f"{scheme}://{conn.host}:{port}/rest/ip/dhcp-server/lease"))
