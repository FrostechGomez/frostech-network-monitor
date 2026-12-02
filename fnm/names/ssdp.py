"""SSDP / UPnP discovery: what a device says it is.

Once per ``fnm-names`` cycle a single ``M-SEARCH`` goes to the SSDP multicast
group (239.255.255.250:1900); devices answer by unicast with the URL of their
description XML. For devices being checked, that XML is fetched **only from
the address that answered** (never a redirect elsewhere), capped at
:data:`MAX_BYTES` and :data:`FETCH_TIMEOUT`, and parsed with DTDs and entities
refused. It yields ``deviceType``, ``manufacturer``, ``modelName`` and
``friendlyName``.
"""

from __future__ import annotations

import http.client
import ipaddress
import socket
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

GROUP = ("239.255.255.250", 1900)
MAX_BYTES = 64 * 1024
FETCH_TIMEOUT = 2.0
LISTEN = 2.0
MAX_DEVICES = 256

MSEARCH = (
    "M-SEARCH * HTTP/1.1\r\n"
    "HOST: 239.255.255.250:1900\r\n"
    'MAN: "ssdp:discover"\r\n'
    "MX: 1\r\n"
    "ST: upnp:rootdevice\r\n"
    "USER-AGENT: FNM/0.4 UPnP/1.1\r\n\r\n"
).encode()

FIELDS = ("deviceType", "manufacturer", "modelName", "modelNumber", "friendlyName")


class DescriptionError(ValueError):
    pass


def parse_response(data: bytes, ip: str) -> str | None:
    """``LOCATION`` of an M-SEARCH reply, only if it points back at ``ip`` over http."""
    try:
        text = data[:2048].decode("ascii", "replace")
    except Exception:  # pragma: no cover - decode with replace never raises
        return None
    lines = text.split("\r\n")
    if not lines or not lines[0].upper().startswith("HTTP/1.1 200"):
        return None
    for line in lines[1:]:
        key, _, value = line.partition(":")
        if key.strip().lower() == "location":
            url = value.strip()
            parts = urlsplit(url)
            if parts.scheme == "http" and parts.hostname == ip and len(url) <= 512:
                return url
    return None


def discover(timeout: float = LISTEN) -> dict[str, str]:
    """Send one M-SEARCH and collect ``{ip: location}`` for private addresses."""
    found: dict[str, str] = {}
    deadline = time.monotonic() + timeout
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            s.sendto(MSEARCH, GROUP)
            while len(found) < MAX_DEVICES:
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                s.settimeout(left)
                try:
                    data, addr = s.recvfrom(2048)
                except socket.timeout:
                    break
                ip = addr[0]
                if ip in found or not ipaddress.ip_address(ip).is_private:
                    continue
                loc = parse_response(data, ip)
                if loc:
                    found[ip] = loc
    except OSError:
        pass
    return found


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _clean(value: str | None) -> str | None:
    if not value:
        return None
    v = " ".join("".join(ch for ch in value if ch.isprintable()).split())
    return v[:80] or None


def parse_description(body: bytes) -> dict[str, str]:
    """Fields of the root ``<device>`` in a UPnP description document."""
    if len(body) > MAX_BYTES:
        raise DescriptionError("too large")
    head = body[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in body.upper():
        raise DescriptionError("DTDs are not accepted")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise DescriptionError(str(exc)) from None
    device = next((el for el in root if _local(el.tag) == "device"), None)
    if device is None:
        raise DescriptionError("no device element")
    out: dict[str, str] = {}
    for el in device:
        name = _local(el.tag)
        if name in FIELDS and (v := _clean(el.text)):
            out[name] = v
    return out


def fetch(location: str, ip: str, timeout: float = FETCH_TIMEOUT) -> dict[str, str]:
    parts = urlsplit(location)
    if parts.scheme != "http" or parts.hostname != ip:
        return {}
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    conn = http.client.HTTPConnection(ip, parts.port or 80, timeout=timeout)
    deadline = time.monotonic() + timeout
    try:
        conn.request("GET", path, headers={"User-Agent": "FNM/0.4", "Accept": "text/xml"})
        resp = conn.getresponse()
        if resp.status != 200:            # redirects are not followed
            return {}
        chunks, size = [], 0
        while size <= MAX_BYTES and time.monotonic() < deadline:
            chunk = resp.read(8192)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        return parse_description(b"".join(chunks))
    except (OSError, http.client.HTTPException, DescriptionError):
        return {}
    finally:
        conn.close()
