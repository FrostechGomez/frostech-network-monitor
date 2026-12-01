"""Network helpers: validation, auto-detection and MAC utilities.

Values that end up as arguments to arp-scan are validated here with strict
whitelists. arp-scan is always executed with an argument list (never a
shell), so this is defence in depth against option/command injection.
"""

from __future__ import annotations

import ipaddress
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

_IFACE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,14}$")
_MAC_RE = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")


def is_valid_iface(name: str) -> bool:
    return bool(_IFACE_RE.match(name)) and name not in {".", ".."}


def is_valid_cidr(value: str, *, max_hosts: int = 4096) -> bool:
    try:
        net = ipaddress.IPv4Network(value, strict=False)
    except (ValueError, TypeError):
        return False
    if "/" not in value:
        return False
    return 1 <= net.num_addresses <= max_hosts and not net.is_loopback and not net.is_multicast


def normalize_mac(mac: str) -> str | None:
    m = mac.strip().lower().replace("-", ":")
    return m if _MAC_RE.match(m) else None


def is_random_mac(mac: str) -> bool:
    """True when the locally-administered bit is set (private/rotating MACs)."""
    try:
        first = int(mac.split(":")[0], 16)
    except (ValueError, IndexError):
        return False
    return bool(first & 0b10)


def is_valid_ipv4(value: str) -> bool:
    try:
        ipaddress.IPv4Address(value)
        return True
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class Interface:
    name: str
    cidr: str          # network, e.g. 192.168.1.0/24
    address: str       # host address, e.g. 192.168.1.10
    is_default: bool


def default_route_iface(proc_route: Path = Path("/proc/net/route")) -> str | None:
    try:
        lines = proc_route.read_text().splitlines()[1:]
    except OSError:
        return None
    for line in lines:
        parts = line.split()
        if len(parts) > 2 and parts[1] == "00000000" and is_valid_iface(parts[0]):
            return parts[0]
    return None


def list_interfaces() -> list[Interface]:
    """Return IPv4 interfaces (excluding loopback) using ``ip -j``."""
    ip_bin = shutil.which("ip") or "/usr/sbin/ip"
    try:
        out = subprocess.run(
            [ip_bin, "-j", "-4", "addr", "show"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout
        data = json.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    default = default_route_iface()
    result: list[Interface] = []
    for link in data:
        name = link.get("ifname", "")
        if not is_valid_iface(name) or name == "lo":
            continue
        for addr in link.get("addr_info", []):
            if addr.get("family") != "inet":
                continue
            try:
                iface = ipaddress.IPv4Interface(f"{addr['local']}/{addr['prefixlen']}")
            except (KeyError, ValueError):
                continue
            if iface.is_loopback or iface.is_link_local:
                continue
            result.append(Interface(name, str(iface.network), str(iface.ip), name == default))
    result.sort(key=lambda i: (not i.is_default, i.name))
    return result


def resolve_target(iface_setting: str, cidr_setting: str) -> tuple[str, str]:
    """Pick interface and CIDR from settings, auto-detecting what is empty.

    Raises ``LookupError`` if nothing usable is found.
    """
    ifaces = list_interfaces()
    chosen: Interface | None = None
    if iface_setting:
        chosen = next((i for i in ifaces if i.name == iface_setting), None)
        if chosen is None and not cidr_setting:
            raise LookupError(f"interface {iface_setting} has no IPv4 address")
        iface_name = iface_setting
    else:
        if not ifaces:
            raise LookupError("no IPv4 interface found")
        chosen = ifaces[0]
        iface_name = chosen.name
    cidr = cidr_setting or (chosen.cidr if chosen else "")
    if not is_valid_cidr(cidr):
        raise LookupError(f"network {cidr} is not scannable (max 4096 addresses)")
    return iface_name, cidr
