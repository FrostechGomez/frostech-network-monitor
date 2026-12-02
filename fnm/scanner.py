"""Scanner daemon (``fnm-scanner``).

Runs as an unprivileged user with only CAP_NET_RAW (granted by systemd).
It never talks to the internet and cannot read the secrets file.
"""

from __future__ import annotations

import fcntl
import logging
import os
import signal
import sqlite3
import sys
import time

from . import __version__, arpscan, engine, simulator
from . import settings as settings_mod
from .config import Config, load_config
from .db import add_event, connect, init_db, now, transaction
from .dhcp import store as dhcp_store
from .netutil import resolve_target

log = logging.getLogger("fnm.scanner")

POLL_SECONDS = 3
HEARTBEAT_SECONDS = 60
PRUNE_SECONDS = 86400


class Scanner:
    def __init__(self, cfg: Config, conn: sqlite3.Connection):
        self.cfg = cfg
        self.conn = conn
        self.stop = False
        self._last_heartbeat = 0
        self._last_prune = 0

    # ---- state -----------------------------------------------------------
    def _state(self, **fields) -> None:
        fields["heartbeat_at"] = now()
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE scanner_state SET {cols} WHERE id=1", tuple(fields.values()))
        self._last_heartbeat = fields["heartbeat_at"]

    def _scan_index(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM scan_runs WHERE status='ok'").fetchone()[0])

    # ---- one scan --------------------------------------------------------
    def run_once(self, trigger: str = "schedule") -> dict:
        cfg = settings_mod.get_all(self.conn)
        started = now()
        t0 = time.monotonic()
        run_id = int(self.conn.execute(
            "INSERT INTO scan_runs(started_at, status, trigger) VALUES (?, 'running', ?)",
            (started, trigger),
        ).lastrowid)
        self._state(status="scanning")
        iface = cidr = None
        try:
            if self.cfg.simulation:
                iface, cidr = simulator.SIM_IFACE, simulator.SIM_CIDR
                result = simulator.scan(self._scan_index())
                with transaction(self.conn):       # what fnm-dhcp would have heard
                    for obs in simulator.dhcp_observations(result.hosts):
                        dhcp_store.record(self.conn, obs, now())
            else:
                iface, cidr = resolve_target(cfg["interface"], cfg["cidr"])
                result = arpscan.run(
                    self.cfg.arp_scan_path, iface, cidr,
                    retry=cfg["arp_retry"], timeout_ms=cfg["arp_timeout_ms"],
                    overall_timeout=cfg["scan_timeout_seconds"],
                )
                result = arpscan.with_vendors(result, self.cfg.data_dir)
            stats = engine.apply_scan(self.conn, result.hosts, duplicates=result.duplicates)
        except (arpscan.ScanError, LookupError) as exc:
            status = "timeout" if isinstance(exc, arpscan.ScanTimeout) else "error"
            msg = str(exc)[:300]
            prev = self.conn.execute(
                "SELECT status FROM scan_runs WHERE id<? ORDER BY id DESC LIMIT 1", (run_id,)
            ).fetchone()
            first_failure = prev is None or prev["status"] == "ok"
            with transaction(self.conn):
                self.conn.execute(
                    "UPDATE scan_runs SET finished_at=?, status=?, iface=?, cidr=?, duration_ms=?,"
                    " error=? WHERE id=?",
                    (now(), status, iface, cidr, int((time.monotonic() - t0) * 1000), msg, run_id),
                )
                # Only the first failure of a streak is notified.
                add_event(self.conn, "scan_error", severity="error", actor="scanner",
                          data={"error": msg, "status": status},
                          notified=0 if first_failure else engine.SILENT)
            self._state(status="error", last_error=msg, iface=iface, cidr=cidr)
            log.warning("scan failed: %s", msg)
            return {"status": status, "error": msg}

        prev = self.conn.execute(
            "SELECT status FROM scan_runs WHERE id<? ORDER BY id DESC LIMIT 1", (run_id,)
        ).fetchone()
        with transaction(self.conn):
            self.conn.execute(
                "UPDATE scan_runs SET finished_at=?, status='ok', iface=?, cidr=?, devices_found=?,"
                " new_devices=?, duration_ms=? WHERE id=?",
                (now(), iface, cidr, stats.found, stats.new,
                 int((time.monotonic() - t0) * 1000), run_id),
            )
            if prev is not None and prev["status"] != "ok":
                add_event(self.conn, "scan_recovered", actor="scanner", notified=engine.SILENT)
        self._state(status="idle", last_ok_at=now(), last_error=None, iface=iface, cidr=cidr)
        log.info("scan ok: %d hosts, %d new, %d offline in %.1fs (%s %s)", stats.found, stats.new,
                 stats.offline, time.monotonic() - t0, iface, cidr)
        return {"status": "ok", "found": stats.found, "new": stats.new}

    # ---- loop ------------------------------------------------------------
    def _pending_request(self) -> bool:
        row = self.conn.execute(
            "SELECT id FROM scan_requests WHERE picked_at IS NULL ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            return False
        self.conn.execute(
            "UPDATE scan_requests SET picked_at=? WHERE picked_at IS NULL", (now(),)
        )
        return True

    def loop(self) -> None:
        self._state(status="starting", pid=os.getpid(), version=__version__,
                    simulation=int(self.cfg.simulation))
        add_event(self.conn, "service_started", actor="scanner",
                  data={"component": "scanner", "version": __version__,
                        "simulation": self.cfg.simulation})
        next_scan = now()
        while not self.stop:
            manual = self._pending_request()
            if manual or now() >= next_scan:
                self.run_once("manual" if manual else "schedule")
                interval = settings_mod.get(self.conn, "scan_interval_seconds")
                next_scan = now() + interval
                self._state(next_scan_at=next_scan)
            if now() - self._last_prune >= PRUNE_SECONDS:
                try:
                    engine.prune(self.conn)
                    self.conn.execute("PRAGMA incremental_vacuum(2000)")
                except sqlite3.Error as exc:
                    log.warning("prune failed: %s", exc)
                self._last_prune = now()
            if now() - self._last_heartbeat >= HEARTBEAT_SECONDS:
                self._state(next_scan_at=next_scan)
            for _ in range(POLL_SECONDS * 4):
                if self.stop:
                    break
                time.sleep(0.25)
        self._state(status="stopped")
        add_event(self.conn, "service_stopped", actor="scanner",
                  data={"component": "scanner"}, notified=engine.SILENT)


def main() -> int:
    logging.basicConfig(level=os.environ.get("FNM_LOG_LEVEL", "INFO"),
                        format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    os.umask(0o007)  # DB files must stay group-writable for both services
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    lock = open(cfg.lock_path, "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another scanner instance is already running")
        return 1
    conn = connect(cfg.db_path)
    init_db(conn)
    scanner = Scanner(cfg, conn)

    def _stop(*_):
        scanner.stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    if cfg.simulation:
        log.warning("SIMULATION MODE: all discovered devices are fictitious")
    scanner.loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
