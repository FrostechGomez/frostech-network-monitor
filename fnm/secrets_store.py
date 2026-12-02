"""Secrets (Telegram token, SMTP, MQTT and router passwords) kept outside the database.

Stored in ``secrets.json`` with mode 0600, owned by the web service user.
The scanner service runs as a different user and cannot read it. Values are
never returned by the API — only whether each one is configured.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path

KEYS = ("telegram_bot_token", "smtp_password", "mqtt_password", "router_password")
_lock = threading.Lock()


class SecretStore:
    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict[str, str]:
        try:
            data = json.loads(self.path.read_text())
            return {k: v for k, v in data.items() if k in KEYS and isinstance(v, str)}
        except (OSError, ValueError):
            return {}

    def get(self, key: str) -> str:
        return self._read().get(key, "")

    def status(self) -> dict[str, bool]:
        data = self._read()
        return {k: bool(data.get(k)) for k in KEYS}

    def set(self, key: str, value: str | None) -> None:
        if key not in KEYS:
            raise KeyError(key)
        with _lock:
            data = self._read()
            if value:
                data[key] = value
            else:
                data.pop(key, None)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".secrets-")
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w") as fh:
                    json.dump(data, fh)
                os.replace(tmp, self.path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
