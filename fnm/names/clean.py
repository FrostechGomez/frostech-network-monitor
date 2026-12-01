"""Normalisation shared by every name source."""

from __future__ import annotations

import ipaddress
import re

_BAD = re.compile(r"[\x00-\x1f\x7f]")
_SUFFIXES = (".local", ".lan", ".home", ".localdomain", ".home.arpa", ".fritz.box")
MAX_LEN = 64


def clean_name(raw: str | None, ip: str | None = None) -> str | None:
    """Return a display-safe host name, or ``None`` if it carries no information."""
    if not raw or not isinstance(raw, str):
        return None
    name = _BAD.sub("", raw).strip().rstrip(".").strip()
    low = name.lower()
    for suffix in _SUFFIXES:
        if low.endswith(suffix) and len(low) > len(suffix):
            name = name[: -len(suffix)]
            low = name.lower()
            break
    if not name or name == "*" or low.endswith(".in-addr.arpa") or low in ("localhost", "unknown"):
        return None
    try:
        ipaddress.ip_address(name.replace("-", "."))
        return None                      # "192-168-1-5" style names say nothing new
    except ValueError:
        pass
    if ip and name.replace("-", ".") == ip:
        return None
    return name[:MAX_LEN]
