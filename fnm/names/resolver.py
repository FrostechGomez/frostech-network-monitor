"""``fnm-names``: discover host names without touching the ARP scan.

Runs as its own systemd service (user ``fnm-scan``, **no capabilities**, IP
traffic limited to private ranges, link-local and loopback). Every
:data:`POLL_SECONDS` it

1. reads the DHCP lease file, if one is configured (no network at all), and
2. looks up a bounded batch of online devices whose names are older than
   ``names_refresh_hours`` (new devices first) over mDNS, NetBIOS and PTR,
   each query with a hard one-second timeout, and
3. when identification is on, asks the same devices which services they
   announce (mDNS DNS-SD) and what they are (SSDP/UPnP description), then
   guesses a category for those nobody has classified (:mod:`fnm.classify`).

The scanner never waits for it; both only share short SQLite transactions.
"""

from __future__ import annotations

import fcntl
import json
import logging
import os
import signal
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Union

from .. import __version__, simulator
from .. import settings as settings_mod
from ..config import Config, load_config
from ..db import connect, init_db, now, transaction
from ..dhcp import store as dhcp_store
from . import dns, dnssd, mdns, netbios, ssdp, store, web
from .leases import LeaseFile

log = logging.getLogger("fnm.names")

POLL_SECONDS = 20
BATCH = 32
WORKERS = 8
QUERY_TIMEOUT = 1.0
SSDP_EVERY = 600          # at most one M-SEARCH every 10 minutes


@dataclass
class Found:
    """What one device told us in a cycle."""
    names: dict[str, str] = field(default_factory=dict)              # source -> name
    services: dict[str, dict[str, str | None]] = field(default_factory=dict)  # mdns|ssdp -> {type: name}
    model: str | None = None
    manufacturer: str | None = None
    web: web.WebInfo | None = None


# (mac, ip) -> Found (or just {source: name}, accepted for simple callers/tests)
Lookup = Callable[[str, str], Union[Found, dict]]


def network_lookup(sources: set[str], server: str | None, identify: bool = False,
                   upnp: dict[str, str] | None = None) -> Lookup:
    def run(mac: str, ip: str) -> Found:
        out = Found()
        if "mdns" in sources and (n := mdns.lookup(ip, QUERY_TIMEOUT)):
            out.names["mdns"] = n
        if "netbios" in sources and (n := netbios.lookup(ip, QUERY_TIMEOUT)):
            out.names["netbios"] = n
        if "dns" in sources and (n := dns.lookup(ip, server, QUERY_TIMEOUT)):
            out.names["dns"] = n
        if identify:
            sd = dnssd.lookup(ip, QUERY_TIMEOUT)
            if sd.types:
                out.services["mdns"] = sd.types
            out.model = sd.model
            if upnp and ip in upnp and (desc := ssdp.fetch(upnp[ip], ip)):
                if desc.get("deviceType"):
                    out.services["ssdp"] = {desc["deviceType"][:120]: desc.get("friendlyName")}
                out.model = out.model or desc.get("modelName")
                out.manufacturer = desc.get("manufacturer")
            out.web = web.lookup(ip)
        return out
    return run


def simulated_lookup(sources: set[str], identify: bool = False) -> Lookup:
    def run(mac: str, ip: str) -> Found:
        out = Found(names={k: v for k, v in simulator.names(mac).items()
                           if k in sources and k != "dhcp"})
        if identify:
            ident = simulator.identity(mac)
            out.services = {k: v for k, v in ident.items() if k in ("mdns", "ssdp")}
            out.model, out.manufacturer = ident.get("model"), ident.get("manufacturer")
            if ident.get("web"):
                out.web = web.WebInfo(**ident["web"])
        return out
    return run


class Resolver:
    def __init__(self, cfg: Config, conn: sqlite3.Connection, *, lookup: Lookup | None = None,
                 leases: LeaseFile | None = None):
        self.cfg = cfg
        self.conn = conn
        self.stop = False
        self._lookup = lookup
        self.leases = leases or LeaseFile(cfg.names_dhcp_leases)
        self._pool = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="fnm-names")
        self._upnp: dict[str, str] = {}
        self._upnp_at = 0.0
        self._dhcp_since = 0
        self._reclassified = False

    # ---- state -----------------------------------------------------------
    def _state(self, **fields) -> None:
        fields["heartbeat_at"] = now()
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE resolver_state SET {cols} WHERE id=1", tuple(fields.values()))

    def available_sources(self) -> list[str]:
        # "dhcp" is always usable: fnm-dhcp listens, and a lease file adds to it.
        return ["dhcp", "mdns", "netbios", "dns"]

    # ---- one cycle -------------------------------------------------------
    def _apply_leases(self, ts: int) -> int:
        names = (simulator.dhcp_names() if self.cfg.simulation else self.leases.names())
        if not names:
            return 0
        changed = 0
        with transaction(self.conn):
            for row in self.conn.execute("SELECT id, mac FROM devices").fetchall():
                if row["mac"] in names and store.save(self.conn, row["id"], {"dhcp": names[row["mac"]]}, ts):
                    changed += 1
        return changed

    def _apply_dhcp(self, ts: int) -> int:
        """Copy what fnm-dhcp heard since the last cycle onto the matching devices."""
        since, self._dhcp_since = self._dhcp_since, ts
        changed = 0
        with transaction(self.conn):
            for dev_id in dhcp_store.devices_heard_since(self.conn, since):
                if dhcp_store.apply(self.conn, dev_id, ts):
                    store.auto_classify(self.conn, dev_id, ts)
                    changed += 1
        return changed

    def run_once(self) -> dict:
        cfg = settings_mod.get_all(self.conn)
        if not cfg["names_enabled"]:
            self._state(status="disabled", sources=json.dumps(self.available_sources()))
            return {"status": "disabled"}
        t0, ts = time.monotonic(), now()
        sources = set(cfg["names_sources"])
        self._state(status="resolving", sources=json.dumps(self.available_sources()))
        resolved = self._apply_leases(ts) if "dhcp" in sources else 0
        if "dhcp" in sources:
            resolved += self._apply_dhcp(ts)
        if not self._reclassified and cfg["identify_enabled"]:
            # Once per start: rules, name ranking or the vendor database may be newer
            # than the last run.
            self._reclassified = True
            with transaction(self.conn):
                for (dev_id,) in self.conn.execute(
                        "SELECT DISTINCT device_id FROM device_names").fetchall():
                    store.refresh_best(self.conn, dev_id, ts)
                for (dev_id,) in self.conn.execute(
                        "SELECT id FROM devices WHERE category_source='auto'"
                        " OR (category_source IS NULL AND category='unknown')").fetchall():
                    store.auto_classify(self.conn, dev_id, ts)

        net_sources = sources - {"dhcp"}
        identify = bool(cfg["identify_enabled"])
        due = self.conn.execute(
            "SELECT id, mac, ip FROM devices WHERE presence='online' AND ip IS NOT NULL"
            " AND (names_checked_at IS NULL OR names_checked_at < ?)"
            " ORDER BY names_checked_at IS NOT NULL, names_checked_at, id LIMIT ?",
            (ts - cfg["names_refresh_hours"] * 3600, BATCH),
        ).fetchall() if (net_sources or identify) else []
        if due:
            lookup = self._lookup
            if lookup is None and self.cfg.simulation:
                lookup = simulated_lookup(net_sources, identify)
            elif lookup is None:
                if identify and time.monotonic() - self._upnp_at > SSDP_EVERY:
                    self._upnp, self._upnp_at = ssdp.discover(), time.monotonic()
                lookup = network_lookup(net_sources, dns.nameserver(), identify, self._upnp)
            results = list(self._pool.map(lambda r: lookup(r["mac"], r["ip"]), due))
            ts = now()
            with transaction(self.conn):
                for row, found in zip(due, results):
                    if isinstance(found, dict):
                        found = Found(names=found)
                    changed = bool(found.names) and store.save(self.conn, row["id"], found.names, ts)
                    if identify:
                        for source, services in found.services.items():
                            changed = store.save_services(self.conn, row["id"], source, services, ts) or changed
                        changed = store.set_identity(self.conn, row["id"], found.model,
                                                     found.manufacturer) or changed
                        if found.web is not None and found.web.found:
                            changed = store.set_web(self.conn, row["id"], found.web) or changed
                        store.auto_classify(self.conn, row["id"], ts)
                    if changed:
                        resolved += 1
                store.mark_checked(self.conn, [r["id"] for r in due], ts)
        ms = int((time.monotonic() - t0) * 1000)
        error = self.leases.error if "dhcp" in sources else None
        self._state(status="error" if error else "idle", last_run_at=ts, last_run_ms=ms,
                    last_resolved=resolved, last_error=error)
        if due or resolved:
            log.info("names: %d checked, %d updated in %d ms", len(due), resolved, ms)
        return {"status": "ok", "checked": len(due), "resolved": resolved, "ms": ms}

    # ---- loop ------------------------------------------------------------
    def loop(self) -> None:
        self._state(status="starting", pid=os.getpid(), version=__version__,
                    sources=json.dumps(self.available_sources()))
        while not self.stop:
            try:
                self.run_once()
            except sqlite3.Error as exc:            # never die on a busy/locked database
                log.warning("names cycle failed: %s", exc)
                self._state(status="error", last_error=str(exc)[:300])
            for _ in range(POLL_SECONDS * 4):
                if self.stop:
                    break
                time.sleep(0.25)
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._state(status="stopped")


def main() -> int:
    logging.basicConfig(level=os.environ.get("FNM_LOG_LEVEL", "INFO"),
                        format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    os.umask(0o007)
    lock = open(cfg.data_dir / "names.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another fnm-names instance is already running")
        return 1
    conn = connect(cfg.db_path)
    init_db(conn)
    resolver = Resolver(cfg, conn)

    def _stop(*_):
        resolver.stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    resolver.loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
