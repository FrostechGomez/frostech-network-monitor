"""Minimal HTTP client for router APIs (standard library only).

Routers almost always use self-signed certificates, so TLS is not verified;
:func:`fnm.router.check_host` already refuses anything outside the local network.
Bodies are capped so a misbehaving device cannot exhaust memory.
"""

from __future__ import annotations

import base64
import http.cookiejar
import json as jsonlib
import ssl
import urllib.error
import urllib.request
from typing import Any

from . import RouterError

MAX_BODY = 4 * 1024 * 1024
USER_AGENT = "frostech-network-monitor (router client list)"


def _ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


class Session:
    """Cookies kept between calls; optional basic or digest authentication."""

    def __init__(self, timeout: float = 8.0, *, basic: tuple[str, str] | None = None,
                 digest: tuple[str, str] | None = None, url_for_digest: str | None = None):
        self.timeout = timeout
        self.basic = basic
        handlers: list[Any] = [urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                               urllib.request.HTTPSHandler(context=_ctx())]
        if digest:
            mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
            mgr.add_password(None, url_for_digest, digest[0], digest[1])
            handlers.append(urllib.request.HTTPDigestAuthHandler(mgr))
        self.opener = urllib.request.build_opener(*handlers)
        self.headers: dict[str, str] = {}

    def request(self, method: str, url: str, *, json: Any = None, data: bytes | None = None,
                headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
        h = {"User-Agent": USER_AGENT, "Accept": "application/json, text/xml, */*", **self.headers,
             **(headers or {})}
        if json is not None:
            data = jsonlib.dumps(json).encode()
            h["Content-Type"] = "application/json"
        if self.basic:
            token = base64.b64encode(f"{self.basic[0]}:{self.basic[1]}".encode()).decode()
            h["Authorization"] = f"Basic {token}"
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read(MAX_BODY)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise RouterError("the router rejected the user or password") from exc
            raise RouterError(f"HTTP {exc.code} from the router") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            reason = getattr(exc, "reason", exc)
            raise RouterError(f"cannot reach the router: {reason}") from exc

    def json(self, method: str, url: str, **kw) -> Any:
        _, _, body = self.request(method, url, **kw)
        try:
            return jsonlib.loads(body or b"null")
        except ValueError as exc:
            raise RouterError("the router did not answer with JSON") from exc
