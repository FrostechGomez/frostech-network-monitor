"""``fnm-container``: run every FNM service in one container (Docker image entry point).

On a Raspberry Pi FNM runs as four systemd services, each with its own user
and only the privileges it needs. A container has no systemd, so this small
supervisor starts the same four programs, restarts any that exits (with a
growing delay, like ``Restart=on-failure``), passes their output through and
stops them all cleanly on SIGTERM/SIGINT (``docker stop``).

The container as a whole should get only ``NET_RAW`` (the scanner and the
DHCP listener need it) and host networking (ARP and DHCP broadcasts do not
cross Docker's bridge). See ``docs/11-docker.md``.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field

log = logging.getLogger("fnm.container")

SERVICES = ("fnm-web", "fnm-scanner", "fnm-names", "fnm-dhcp")
STOP_TIMEOUT = 10
MAX_BACKOFF = 60
STABLE_AFTER = 60          # a service that ran this long gets its backoff reset


@dataclass
class Child:
    name: str
    proc: subprocess.Popen | None = None
    started: float = 0.0
    backoff: float = 1.0
    restart_at: float = 0.0
    restarts: int = field(default=0)


def _command(name: str) -> list[str]:
    # The console scripts sit next to the interpreter in the image's virtualenv.
    path = os.path.join(os.path.dirname(sys.executable), name)
    return [path] if os.path.exists(path) else [sys.executable, "-m", _MODULES[name]]


_MODULES = {"fnm-web": "fnm.web.app", "fnm-scanner": "fnm.scanner",
            "fnm-names": "fnm.names.resolver", "fnm-dhcp": "fnm.dhcp.listener"}


class Supervisor:
    def __init__(self, services: tuple[str, ...] = SERVICES, command=_command):
        self.children = [Child(n) for n in services]
        self.command = command
        self.stopping = False

    def start(self, child: Child) -> None:
        child.proc = subprocess.Popen(self.command(child.name))
        child.started = time.monotonic()
        log.info("started %s (pid %d)", child.name, child.proc.pid)

    def check(self, now: float) -> None:
        for c in self.children:
            if c.proc is None:
                if now >= c.restart_at:
                    self.start(c)
                continue
            code = c.proc.poll()
            if code is None:
                if now - c.started >= STABLE_AFTER:
                    c.backoff = 1.0
                continue
            if code == 0 and c.name == "fnm-dhcp":
                # fnm-dhcp exits 0 when there is nothing to do (simulation): leave it.
                log.info("%s finished", c.name)
                c.proc, c.restart_at = None, float("inf")
                continue
            log.warning("%s exited with code %s; restarting in %.0f s", c.name, code, c.backoff)
            c.proc, c.restart_at = None, now + c.backoff
            c.backoff = min(c.backoff * 2, MAX_BACKOFF)
            c.restarts += 1

    def stop(self) -> None:
        self.stopping = True
        running = [c for c in self.children if c.proc and c.proc.poll() is None]
        for c in running:
            c.proc.send_signal(signal.SIGTERM)
        deadline = time.monotonic() + STOP_TIMEOUT
        for c in running:
            try:
                c.proc.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                log.warning("%s did not stop in time; killing it", c.name)
                c.proc.kill()
                c.proc.wait()

    def run(self) -> int:
        def _signal(*_):
            self.stopping = True
        signal.signal(signal.SIGTERM, _signal)
        signal.signal(signal.SIGINT, _signal)
        while not self.stopping:
            self.check(time.monotonic())
            time.sleep(0.5)
        self.stop()
        return 0


def main() -> int:
    logging.basicConfig(level=os.environ.get("FNM_LOG_LEVEL", "INFO"),
                        format="%(levelname)s %(name)s: %(message)s")
    os.umask(0o007)
    from .config import load_config
    from .db import connect, init_db
    cfg = load_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    # Migrate once before the services race to do it.
    init_db(connect(cfg.db_path))
    log.info("data in %s; web on %s:%s%s", cfg.data_dir, cfg.host, cfg.port,
             " (simulation)" if cfg.simulation else "")
    return Supervisor().run()


if __name__ == "__main__":
    sys.exit(main())
