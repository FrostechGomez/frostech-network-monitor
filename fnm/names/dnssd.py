"""mDNS service discovery (DNS-SD, RFC 6763) by legacy unicast.

1. ``_services._dns-sd._udp.local`` PTR → the service types the device
   announces (``_googlecast._tcp``, ``_ipp._tcp``…).
2. For at most :data:`MAX_DETAIL` well-known types, the type's PTR → the
   instance name and, from the TXT record that usually comes along, the model
   (``md=``, ``model=``, ``am=``, ``ty=``).

Same transport as :mod:`fnm.names.mdns`: unicast UDP to the device's port
5353, no multicast membership, no privileges, one-second timeout each.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .dnswire import PTR, TXT, build_query, parse_records
from .udp import exchange

PORT = 5353
ENUM = "_services._dns-sd._udp.local"
MAX_TYPES = 20
MAX_DETAIL = 2
_TYPE = re.compile(r"^_[a-z0-9][a-z0-9-]{0,40}\._(tcp|udp)$")
# Types whose TXT record names the model, in the order they are worth asking.
DETAIL_TYPES = ("_googlecast._tcp", "_airplay._tcp", "_ipp._tcp", "_raop._tcp", "_hap._tcp",
                "_printer._tcp", "_ipps._tcp")
MODEL_KEYS = ("md", "model", "ty", "am", "usb_mdl", "product")


@dataclass
class Services:
    types: dict[str, str | None] = field(default_factory=dict)   # type -> instance name
    model: str | None = None


def _norm_type(name: str) -> str | None:
    t = name.lower().removesuffix(".").removesuffix(".local")
    return t if _TYPE.match(t) else None


def _clean(value: str, limit: int = 80) -> str | None:
    v = "".join(ch for ch in value if ch.isprintable()).strip().strip("()").strip()
    return v[:limit] or None


def parse_enum(records: list[tuple[str, int, object]]) -> list[str]:
    out: list[str] = []
    for owner, rtype, value in records:
        if rtype == PTR and owner.lower().removesuffix(".") == ENUM:
            t = _norm_type(str(value))
            if t and t not in out:
                out.append(t)
    return out[:MAX_TYPES]


def parse_detail(records: list[tuple[str, int, object]], stype: str) -> tuple[str | None, str | None]:
    """Instance name and model for ``stype`` from a PTR answer (+ TXT additionals)."""
    instance = model = None
    suffix = "." + stype + ".local"
    for owner, rtype, value in records:
        if rtype == PTR and instance is None and _norm_type(owner) == stype:
            full = str(value)
            if full.lower().endswith(suffix):
                instance = _clean(full[:-len(suffix)].replace("\\", ""), 64)
        elif rtype == TXT and isinstance(value, dict) and model is None:
            if owner.lower().endswith(suffix):
                for key in MODEL_KEYS:
                    if value.get(key):
                        model = _clean(value[key])
                        break
    return instance, model


def _ask(ip: str, name: str, timeout: float) -> list[tuple[str, int, object]]:
    txid, query = build_query(name)
    return exchange(ip, PORT, query, timeout, lambda b: parse_records(b, txid)) or []


def lookup(ip: str, timeout: float = 1.0) -> Services:
    out = Services()
    types = parse_enum(_ask(ip, ENUM, timeout))
    if not types:
        return out
    out.types = {t: None for t in types}
    for stype in [t for t in DETAIL_TYPES if t in out.types][:MAX_DETAIL]:
        instance, model = parse_detail(_ask(ip, stype + ".local", timeout), stype)
        out.types[stype] = instance
        out.model = out.model or model
    return out
