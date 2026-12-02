"""Guess the operating system from DHCP option 60 and option 55 (pure rules).

The rules are deliberately few and conservative: a wrong OS is worse than none.
Raw values are stored, so rules can improve later without new captures.
"""

from __future__ import annotations

import re

_ANDROID = re.compile(r"^android-dhcp-(\d+)", re.I)

# (pattern on option 60, OS)
VENDOR_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^MSFT 5\.0", re.I), "Windows"),
    (re.compile(r"^MSFT 98", re.I), "Windows"),
    (re.compile(r"^dhcpcd-[\d.]+:Linux", re.I), "Linux"),
    (re.compile(r"^udhcp", re.I), "Linux (embedded)"),
    (re.compile(r"^PS[345]\b|playstation", re.I), "PlayStation"),
    (re.compile(r"^Nintendo", re.I), "Nintendo"),
    (re.compile(r"^(Cisco|AXIS|Polycom|yealink)", re.I), None),
]


def guess_os(vendor_class: str | None, fingerprint: str | None) -> str | None:
    if vendor_class:
        if m := _ANDROID.match(vendor_class):
            return f"Android {m.group(1)}" if int(m.group(1)) < 100 else "Android"
        for rx, os_name in VENDOR_RULES:
            if rx.search(vendor_class):
                return os_name
        return None
    if not fingerprint:
        return None
    opts = fingerprint.split(",")
    # Apple (iOS, iPadOS, macOS): 1,121,3,6,15,(108,114,)119,252,… and no option 60.
    if opts[:5] == ["1", "121", "3", "6", "15"] and "119" in opts and "252" in opts:
        return "Apple"
    return None


def os_family(os_name: str | None) -> str | None:
    if not os_name:
        return None
    low = os_name.lower()
    for fam in ("android", "windows", "apple", "linux", "playstation", "nintendo"):
        if low.startswith(fam):
            return fam
    return None
