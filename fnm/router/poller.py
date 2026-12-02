"""Background thread of fnm-web that reads the router's client list now and then.

It runs in fnm-web (not fnm-names) because the router password lives in
``secrets.json``, which only the web service user can read. Each poll is one
short exchange with the router; failures are kept in :attr:`last_error` and
retried with a growing delay.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from typing import Callable

from .. import settings as settings_mod
from ..db import now, transaction
from ..secrets_store import SecretStore
from . import Conn, RouterClient, RouterError, fetch
from . import store

log = logging.getLogger("fnm.router")


class RouterPoller:
    def __init__(self, conn_factory: Callable[[], sqlite3.Connection], secrets: SecretStore,
                 simulation: bool = False, fetcher: Callable[[Conn], list[RouterClient]] = fetch):
        self.conn_factory = conn_factory
        self.secrets = secrets
        self.simulation = simulation
        self.fetcher = fetcher
        self.state = "disabled"
        self.last_error: str | None = None
        self.last_ok_at: int | None = None
        self.clients = 0
        self._next = 0.0
        self._stop = threading.Event()
        self._wake = threading.Event()

    def status(self) -> dict:
        return {"state": self.state, "last_error": self.last_error, "last_ok_at": self.last_ok_at,
                "clients": self.clients}

    def _conn_settings(self, cfg: dict) -> Conn:
        return Conn(kind=cfg["router_kind"], host=cfg["router_host"], port=cfg["router_port"],
                    username=cfg["router_username"], password=self.secrets.get("router_password"),
                    site=cfg["router_site"] or "default")

    def read(self, cfg: dict) -> list[RouterClient]:
        if self.simulation:
            from .. import simulator
            return simulator.router_clients()
        return self.fetcher(self._conn_settings(cfg))

    def test(self) -> dict:
        """Read the list once with the saved settings (raises RouterError)."""
        cfg = settings_mod.get_all(self.conn_factory())
        clients = self.read(cfg)
        return {"clients": len(clients), "labelled": sum(1 for c in clients if c.label),
                "sample": [c.name for c in clients if c.name][:5]}

    def poll_once(self) -> int:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        if not cfg["router_enabled"] or not (cfg["router_host"] or self.simulation):
            self.state, self.last_error = "disabled", None
            return 0
        self.state = "reading"
        clients = self.read(cfg)
        ts = now()
        with transaction(conn):
            store.record(conn, clients, ts)
            renamed = store.apply(conn, ts)
        self.state, self.last_error, self.last_ok_at, self.clients = "ok", None, ts, len(clients)
        log.info("router: %d clients, %d devices renamed", len(clients), renamed)
        return renamed

    # ---- thread ------------------------------------------------------------
    def start(self) -> None:
        threading.Thread(target=self._loop, name="fnm-router", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        backoff = 60
        while not self._stop.is_set():
            delay = 60
            try:
                self.poll_once()
                backoff = 60
                if self.state == "ok":
                    cfg = settings_mod.get_all(self.conn_factory())
                    delay = cfg["router_interval_minutes"] * 60
            except RouterError as exc:
                self.state, self.last_error = "error", str(exc)[:200]
                log.warning("router: %s", exc)
                delay, backoff = backoff, min(backoff * 2, 3600)
            except (sqlite3.Error, OSError) as exc:
                self.state, self.last_error = "error", str(exc)[:200]
                log.warning("router: %s", exc)
            except Exception:  # keep the thread alive no matter what
                log.exception("router poller error")
                delay = 300
            self._wake.wait(delay)
            self._wake.clear()
