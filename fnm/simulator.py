"""Simulated network used for development and demos.

ALL DATA PRODUCED HERE IS FICTITIOUS:
* IPs come from TEST-NET-1 (192.0.2.0/24, RFC 5737, reserved for documentation).
* Fixed MACs come from 00:00:5e:00:53:xx (RFC 7042, reserved for documentation).
* Vendor names are prefixed with "[SIM]".
"""

from __future__ import annotations

import hashlib

from .arpscan import Host, ScanResult

SIM_IFACE = "sim0"
SIM_CIDR = "192.0.2.0/24"

# (mac, last octet, vendor, presence probability, appears_after_slot)
_DEVICES = [
    ("00:00:5e:00:53:01", 1, "[SIM] Router Vendor", 1.0, 0),
    ("00:00:5e:00:53:02", 2, "[SIM] Raspberry Pi Trading", 1.0, 0),
    ("00:00:5e:00:53:10", 10, "[SIM] NAS Maker", 1.0, 0),
    ("00:00:5e:00:53:11", 11, "[SIM] Smart TV Corp", 0.7, 0),
    ("00:00:5e:00:53:12", 12, "[SIM] Printer Inc", 0.6, 0),
    ("00:00:5e:00:53:13", 13, "[SIM] Desktop Builder", 0.8, 0),
    ("00:00:5e:00:53:14", 14, "[SIM] Laptop Co", 0.75, 0),
    ("00:00:5e:00:53:15", 15, "[SIM] Smart Plug Ltd", 1.0, 0),
    ("00:00:5e:00:53:16", 16, "[SIM] Smart Plug Ltd", 1.0, 0),
    ("00:00:5e:00:53:17", 17, "[SIM] IP Camera Co", 0.97, 0),
    ("00:00:5e:00:53:18", 18, "[SIM] Game Console Co", 0.4, 0),
    ("00:00:5e:00:53:19", 19, "[SIM] Speaker Co", 0.9, 0),
    ("00:00:5e:00:53:20", 20, "[SIM] Access Point Co", 1.0, 0),
    ("da:00:5e:00:53:21", 21, None, 0.55, 0),     # phone with private MAC
    ("de:00:5e:00:53:22", 22, None, 0.5, 0),      # phone with private MAC
    ("00:00:5e:00:53:30", 30, "[SIM] Tablet Co", 0.5, 3),
    ("00:00:5e:00:53:40", 40, "[SIM] Unknown IoT", 0.85, 6),
    ("ce:00:5e:00:53:41", 41, None, 0.6, 9),
]


def _roll(*parts: object) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:4], "big") / 0xFFFFFFFF


def scan(scan_index: int) -> ScanResult:
    """Return the simulated hosts for the ``scan_index``-th scan (0-based)."""
    hosts: list[Host] = []
    for mac, octet, vendor, prob, after in _DEVICES:
        if scan_index < after:
            continue
        # Presence is decided in "sessions" of 5 scans, like a real device that
        # stays connected for a while, instead of flipping on every scan.
        if _roll(mac, scan_index // 5) > prob:
            continue
        last = octet
        if octet == 30 and (scan_index // 12) % 2 == 1:   # tablet gets a new DHCP lease
            last = 130
        hosts.append(Host(ip=f"192.0.2.{last}", mac=mac, vendor=vendor))
    return ScanResult(hosts=hosts, duplicates=[], raw_lines=len(hosts))
