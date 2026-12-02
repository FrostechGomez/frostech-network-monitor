"""Read the client list of the home router (optional, read only).

Many routers already know what each device is called: the name it sent over
DHCP and, better, the label someone gave it in the router's own interface
("Tele salón", "Impresora oficina"). This package asks the router for that list
over its documented API, never changes anything on it, and only talks to a
private address.

Supported (``router_kind``):

==========  ===============================================================
openwrt     ubus JSON-RPC (``/ubus``, LuCI's ``luci-rpc``): DHCP leases and
            host hints. Needs ``rpcd`` with the ``luci-rpc`` object (OpenWrt 21+).
mikrotik    RouterOS v7 REST API (``/rest/ip/dhcp-server/lease``); the lease
            *comment* is the label.
fritzbox    TR-064 ``Hosts`` service (port 49000, digest auth): the host list.
unifi       UniFi Network: UniFi OS consoles (``/proxy/network/…``) and the
            classic controller on port 8443 (``stat/sta``); the client *name*
            is the label.
==========  ===============================================================

Each provider is a function ``(Conn) -> list[RouterClient]`` built on a tiny
HTTP helper that a test can replace.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field

KINDS = ("openwrt", "mikrotik", "fritzbox", "unifi")


class RouterError(Exception):
    """The router could not be read (unreachable, refused, wrong credentials...)."""


@dataclass(frozen=True)
class RouterClient:
    mac: str
    ip: str | None = None
    hostname: str | None = None          # what the device sent (DHCP)
    label: str | None = None             # what a person called it in the router
    interface: str | None = None         # "wifi" | "wired" | None
    ssid: str | None = None
    active: bool | None = None

    @property
    def name(self) -> str | None:
        return self.label or self.hostname


@dataclass
class Conn:
    kind: str
    host: str
    username: str = ""
    password: str = ""
    port: int = 0                        # 0 = the kind's default
    site: str = "default"                # UniFi site
    timeout: float = 8.0
    extra: dict = field(default_factory=dict)


def check_host(host: str) -> str:
    """Resolve ``host`` and refuse anything that is not on the local network."""
    host = (host or "").strip()
    if not host:
        raise RouterError("router not configured")
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise RouterError(f"cannot resolve {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not (ip.is_private or ip.is_link_local) or ip.is_loopback:
            raise RouterError("the router must be on your local network")
    return host


def fetch(conn: Conn) -> list[RouterClient]:
    from . import fritzbox, mikrotik, openwrt, unifi
    providers = {"openwrt": openwrt.fetch, "mikrotik": mikrotik.fetch,
                 "fritzbox": fritzbox.fetch, "unifi": unifi.fetch}
    if conn.kind not in providers:
        raise RouterError(f"unknown router type {conn.kind!r}")
    check_host(conn.host)
    clients = providers[conn.kind](conn)
    # one entry per MAC, the most informative one
    best: dict[str, RouterClient] = {}
    for c in clients:
        cur = best.get(c.mac)
        if cur is None or (c.label and not cur.label) or (c.active and not cur.active):
            best[c.mac] = c
    return list(best.values())
