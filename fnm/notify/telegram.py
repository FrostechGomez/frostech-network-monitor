"""Minimal Telegram Bot API client using long polling (no inbound ports)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .net import opener

API = "https://api.telegram.org"


class TelegramError(RuntimeError):
    pass


class TelegramClient:
    def __init__(self, token: str):
        self._token = token

    def _sanitize(self, text: str) -> str:
        return text.replace(self._token, "***") if self._token else text

    def call(self, method: str, payload: dict | None = None, timeout: int = 20) -> dict | list:
        if not self._token:
            raise TelegramError("bot token not configured")
        url = f"{API}/bot{self._token}/{method}"
        data = json.dumps(payload or {}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with opener.open(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            try:
                desc = json.loads(exc.read().decode()).get("description", "")
            except Exception:
                desc = ""
            raise TelegramError(self._sanitize(f"HTTP {exc.code} {desc}".strip())) from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise TelegramError(self._sanitize(f"{type(exc).__name__}: {exc}")[:200]) from None
        if not body.get("ok"):
            raise TelegramError(self._sanitize(str(body.get("description", "error"))))
        return body["result"]

    def send(self, chat_id: int, text: str, buttons: list[list[dict]] | None = None,
             reply_markup: dict | None = None) -> dict:
        payload: dict = {"chat_id": chat_id, "text": text[:4000], "parse_mode": "HTML",
                         "disable_web_page_preview": True}
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        elif reply_markup:
            payload["reply_markup"] = reply_markup
        return self.call("sendMessage", payload)  # type: ignore[return-value]
