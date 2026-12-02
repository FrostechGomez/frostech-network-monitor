"""Read what a device's own web page says it is (title, server, login realm).

Routers, cameras, printers, NAS, smart plugs and many servers have an admin page
whose ``<title>`` names them ("TP-Link Archer C6", "HP LaserJet M404",
"Synology DiskStation"). For each device, at most once per refresh, fnm-names
does a single ``GET /`` on ports 80, 443 and 8080 (in that order, stopping at the
first that answers): only to that private IP, 3 s per attempt, ≤ 64 KB read,
at most one redirect and only to the same IP. Nothing is ever sent but the
request line and a fixed User-Agent; TLS certificates are not checked because
the page is only read, never trusted.
"""

from __future__ import annotations

import html
import http.client
import re
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit

PORTS = ((80, False), (443, True), (8080, False))
TIMEOUT = 3.0            # embedded web servers can be slow to answer
MAX_BODY = 64 * 1024
MAX_TEXT = 80
USER_AGENT = "frostech-network-monitor (device identification)"

_TITLE = re.compile(rb"<title[^>]*>(.*?)</title", re.I | re.S)
_CHARSET = re.compile(rb"""charset=["']?([A-Za-z0-9_\-]{2,32})""", re.I)
_REALM = re.compile(r'realm="([^"]{1,120})"', re.I)
_SPACES = re.compile(r"\s+")
# Titles that say nothing about the device.
_GENERIC = re.compile(
    r"^(login|log ?in|sign ?in|index|index\.html?|home|web|web ?ui|web ?server|document|untitled|"
    r"redirect(ing)?|loading\.*|welcome|it works!?|404.*|403.*|401.*|error.*|not found|"
    r"forbidden|unauthorized|default page|test page|apache.*default page.*|nginx|"
    r"welcome to nginx!?|iis windows server|please wait\.*|management|admin|"
    r"http server|embedded web server|\W*)$", re.I)


@dataclass(frozen=True)
class WebInfo:
    title: str | None = None
    server: str | None = None       # Server header
    realm: str | None = None        # WWW-Authenticate realm (often the model)
    port: int | None = None
    https: bool = False

    @property
    def found(self) -> bool:
        return bool(self.title or self.server or self.realm)

    def summary(self) -> str | None:
        return self.title or self.realm or None


def clean_text(raw: str | None) -> str | None:
    if not raw:
        return None
    s = html.unescape(raw)
    s = "".join(ch if ch.isprintable() else " " for ch in s)
    s = _SPACES.sub(" ", s).strip()
    return s[:MAX_TEXT] or None


def useful_title(title: str | None) -> str | None:
    t = clean_text(title)
    return None if not t or _GENERIC.match(t) else t


def parse_title(body: bytes, content_type: str | None = None) -> str | None:
    m = _TITLE.search(body)
    if not m:
        return None
    charset = None
    if content_type and (c := _CHARSET.search(content_type.encode("latin-1", "ignore"))):
        charset = c.group(1).decode()
    elif (c := _CHARSET.search(body[:4096])):
        charset = c.group(1).decode()
    try:
        text = m.group(1).decode(charset or "utf-8", errors="replace")
    except LookupError:
        text = m.group(1).decode("utf-8", errors="replace")
    return useful_title(text)


def _request(ip: str, port: int, tls: bool, path: str, timeout: float):
    if tls:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection(ip, port, timeout=timeout, context=ctx)
    else:
        conn = http.client.HTTPConnection(ip, port, timeout=timeout)
    try:
        conn.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": "text/html",
                                           "Connection": "close"})
        resp = conn.getresponse()
        body = resp.read(MAX_BODY) if resp.status < 300 or resp.status == 401 else b""
        return resp.status, dict((k.lower(), v) for k, v in resp.getheaders()), body
    finally:
        conn.close()


def _same_host_redirect(ip: str, port: int, tls: bool, location: str) -> tuple[int, bool, str] | None:
    u = urlsplit(location)
    if u.scheme and u.scheme not in ("http", "https"):
        return None
    if u.hostname and u.hostname != ip:
        return None                                 # never leave the device
    new_tls = (u.scheme == "https") if u.scheme else tls
    new_port = u.port or ((443 if new_tls else 80) if u.scheme else port)
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    if not path.startswith("/"):
        path = "/" + path
    return new_port, new_tls, path


def probe(ip: str, port: int, tls: bool, timeout: float = TIMEOUT) -> WebInfo | None:
    path = "/"
    for _ in range(2):                              # the page and at most one redirect
        try:
            status, headers, body = _request(ip, port, tls, path, timeout)
        except (OSError, http.client.HTTPException, ssl.SSLError, ValueError):
            return None
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            nxt = _same_host_redirect(ip, port, tls, headers["location"])
            if nxt is None:
                break
            port, tls, path = nxt
            continue
        realm = None
        if status == 401 and (m := _REALM.search(headers.get("www-authenticate", ""))):
            realm = useful_title(m.group(1))
        return WebInfo(title=parse_title(body, headers.get("content-type")),
                       server=clean_text(headers.get("server")), realm=realm, port=port, https=tls)
    return WebInfo(server=None, port=port, https=tls)


def lookup(ip: str, timeout: float = TIMEOUT) -> WebInfo | None:
    """First answering port wins; ``None`` if the device has no web page."""
    for port, tls in PORTS:
        try:
            with socket.create_connection((ip, port), timeout=min(timeout, 0.8)):
                pass
        except OSError:
            continue
        info = probe(ip, port, tls, timeout)
        if info is not None:
            return info
    return None
