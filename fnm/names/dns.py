"""Reverse DNS (PTR) through the system resolver.

Many home routers register the host name a device sends in its DHCP request
in their local DNS, so this is often the cheapest source of all. The query
goes to the first IPv4 ``nameserver`` in ``/etc/resolv.conf`` (on Raspberry
Pi OS usually the router itself or systemd-resolved at 127.0.0.53).
"""

from __future__ import annotations

from pathlib import Path

from ..netutil import is_valid_ipv4
from .clean import clean_name
from .dnswire import build_query, parse_ptr_answers, reverse_name
from .udp import exchange

RESOLV_CONF = Path("/etc/resolv.conf")


def nameserver(path: Path = RESOLV_CONF) -> str | None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "nameserver" and is_valid_ipv4(parts[1]):
            return parts[1]
    return None


def lookup(ip: str, server: str | None, timeout: float = 1.0) -> str | None:
    if not server:
        return None
    txid, query = build_query(reverse_name(ip))
    answers = exchange(server, 53, query, timeout, lambda b: parse_ptr_answers(b, txid))
    for a in answers or []:
        name = clean_name(a, ip)
        if name:
            # Keep only the host part: "laptop.example.lan" -> "laptop".
            return name.split(".")[0] or None
    return None
