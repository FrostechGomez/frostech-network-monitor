"""AVM Fritz!Box over TR-064 (port 49000, HTTP digest authentication).

``X_AVM-DE_GetHostListPath`` on the ``Hosts:1`` service returns the path of an
XML file listing every host the box knows (name, MAC, IP, active, interface).
The host name there is the one shown (and editable) in the Fritz!Box interface,
so it is treated as a label. TR-064 access must be allowed (Heimnetz ›
Netzwerk › Netzwerkeinstellungen › «Zugriff für Anwendungen zulassen»).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..netutil import normalize_mac
from . import Conn, RouterClient, RouterError
from .http import Session

SERVICE = "urn:dslforum-org:service:Hosts:1"
CONTROL = "/upnp/control/hosts"
ACTION = "X_AVM-DE_GetHostListPath"
ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
    's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
    f'<s:Body><u:{ACTION} xmlns:u="{SERVICE}"/></s:Body></s:Envelope>'
)
_PATH = re.compile(rb"<NewX_AVM-DE_HostListPath>([^<]{1,200})</NewX_AVM-DE_HostListPath>")


def parse(xml: bytes) -> list[RouterClient]:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise RouterError("unexpected host list from the Fritz!Box") from exc
    out = []
    for item in root.iter("Item"):
        get = lambda tag: (item.findtext(tag) or "").strip() or None  # noqa: E731
        mac = normalize_mac(get("MACAddress") or "")
        if not mac:
            continue
        iface = (get("InterfaceType") or "").lower()
        out.append(RouterClient(
            mac=mac, ip=get("IPAddress"), label=get("HostName"),
            interface="wifi" if "802.11" in iface else ("wired" if "ethernet" in iface else None),
            active=get("Active") == "1"))
    return out


def fetch(conn: Conn) -> list[RouterClient]:
    port = conn.port or 49000
    base = f"{'https' if port == 49443 else 'http'}://{conn.host}:{port}"
    s = Session(conn.timeout, digest=(conn.username or "", conn.password), url_for_digest=base)
    _, _, body = s.request("POST", base + CONTROL, data=ENVELOPE.encode(), headers={
        "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{SERVICE}#{ACTION}"'})
    m = _PATH.search(body)
    if not m:
        raise RouterError("the Fritz!Box did not return its host list")
    path = m.group(1).decode()
    if not path.startswith("/"):
        path = "/" + path
    _, _, xml = s.request("GET", base + path)
    return parse(xml)
