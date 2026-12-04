"""Names people recognise: «Cámara Dahua» instead of «Zhejiang Dahua Technology Co., Ltd.».

The word lists live in brands.json, which the web interface reads too
(frontend/src/lib/brands.js), so both say the same thing.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_DIGITS = re.compile(r"\d")
_MACLIKE = re.compile(r"^[0-9a-f]{2}([:-]?[0-9a-f]{2}){5}$", re.I)


@lru_cache(maxsize=1)
def _data() -> dict:
    data = json.loads((Path(__file__).with_name("brands.json")).read_text(encoding="utf-8"))
    data["known_sorted"] = sorted(data["known"].items(), key=lambda kv: -len(kv[0]))
    data["legal_set"] = set(data["legal"])
    # Longest first, so «viet nam» goes before «nam» would.
    data["places_re"] = re.compile(r"\b(" + "|".join(re.escape(p) for p in sorted(data["places"], key=len, reverse=True)) + r")\b", re.I)
    return data


def short_brand(vendor: str | None) -> str | None:
    """The maker's everyday name, or None when the string names no maker."""
    if not vendor:
        return None
    d = _data()
    s = " ".join(vendor.split())
    low = s.lower()
    if low in d["not_brands"]:
        return None
    for key, name in d["known_sorted"]:
        if low.startswith(key):
            return name
    s = d["places_re"].sub(" ", s)
    words = [w for w in re.split(r"[\s,]+", s) if w and w.lower().strip("()") not in d["legal_set"]]
    if not words:
        return None
    words = [w.capitalize() if w.isalpha() and w.isupper() and len(w) > 4 else w for w in words[:2]]
    return " ".join(words)


def cryptic(name: str | None) -> bool:
    """A host name that reads like a serial number («HB8C_BK2653244_EZVIZ»)."""
    return bool(name) and (len(_DIGITS.findall(name)) >= 6 or bool(_MACLIKE.match(name)))


def friendly_name(dev: dict, category_label: str | None = None, brand_first: bool = False) -> str | None:
    """What to call a device the user has not named.

    Its own name first, then a readable host name or web title, then
    «<what it is> <brand>» («Cámara Dahua»; «Dahua camera» with brand_first).
    None when nothing at all is known.
    """
    if dev.get("name"):
        return dev["name"]
    host = dev.get("hostname")
    if host and not cryptic(host):
        return host
    web = dev.get("web_title")
    if web and web.lower() not in _data()["not_brands"]:
        return web
    brand = short_brand(dev.get("vendor"))
    if category_label and brand:
        return f"{brand} {category_label[:1].lower() + category_label[1:] if category_label[1:2].islower() else category_label}" if brand_first else f"{category_label} {brand}"
    return brand or category_label or host or None
