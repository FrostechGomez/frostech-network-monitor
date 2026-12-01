"""Read host names from a DHCP server's lease file (keyed by MAC).

Only useful when this machine *is* the DHCP server (dnsmasq, Pi-hole,
ISC dhcpd, Kea). The path comes from ``fnm.toml`` (``[names] dhcp_leases``),
never from the web UI, so the web service can't make another process read
arbitrary files. Supported formats are detected from the content.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from ..netutil import normalize_mac
from .clean import clean_name

MAX_BYTES = 4 * 1024 * 1024

_ISC_LEASE = re.compile(r"lease\s+(\d+\.\d+\.\d+\.\d+)\s*\{(.*?)\}", re.S)
_ISC_MAC = re.compile(r"hardware\s+ethernet\s+([0-9a-fA-F:]{17})\s*;")
_ISC_HOST = re.compile(r'client-hostname\s+"([^"]*)"\s*;')
_ISC_STATE = re.compile(r"binding\s+state\s+(\w+)\s*;")


def parse_dnsmasq(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 4:
            mac, ip, host = normalize_mac(parts[1]), parts[2], parts[3]
            name = clean_name(host, ip)
            if mac and name:
                out[mac] = name
    return out


def parse_isc(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for ip, body in _ISC_LEASE.findall(text):      # later leases override earlier ones
        mac_m, host_m, state_m = _ISC_MAC.search(body), _ISC_HOST.search(body), _ISC_STATE.search(body)
        if not mac_m or not host_m or (state_m and state_m.group(1) not in ("active", "static")):
            continue
        mac, name = normalize_mac(mac_m.group(1)), clean_name(host_m.group(1), ip)
        if mac and name:
            out[mac] = name
    return out


def parse_kea(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in csv.DictReader(io.StringIO(text)):
        mac, name = normalize_mac(row.get("hwaddr") or ""), clean_name(row.get("hostname"), row.get("address"))
        if mac and name and (row.get("state") or "0") == "0":
            out[mac] = name
    return out


def parse(text: str) -> dict[str, str]:
    head = text.lstrip()[:200]
    if head.startswith("address,hwaddr"):
        return parse_kea(text)
    if "lease " in text and "{" in text:
        return parse_isc(text)
    return parse_dnsmasq(text)


class LeaseFile:
    """Caches the parsed file and re-reads it only when it changes."""

    def __init__(self, path: str):
        self.path = Path(path) if path else None
        self._stamp: tuple[float, int] | None = None
        self._names: dict[str, str] = {}
        self.error: str | None = None

    @property
    def configured(self) -> bool:
        return self.path is not None

    def names(self) -> dict[str, str]:
        if self.path is None:
            return {}
        try:
            st = self.path.stat()
            stamp = (st.st_mtime, st.st_size)
            if stamp != self._stamp:
                with self.path.open("rb") as fh:
                    data = fh.read(MAX_BYTES)
                self._names = parse(data.decode("utf-8", "replace"))
                self._stamp = stamp
            self.error = None
        except OSError as exc:
            self.error = f"{self.path}: {exc.strerror or exc}"
            self._names, self._stamp = {}, None
        return self._names
