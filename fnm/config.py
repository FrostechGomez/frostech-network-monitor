"""Static configuration loaded from a TOML file and environment variables.

Runtime-tunable values (scan interval, thresholds...) live in the database,
see :mod:`fnm.settings`. This module only holds what must be known at boot.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_PATH = Path("/etc/fnm/fnm.toml")


@dataclass(frozen=True)
class Config:
    data_dir: Path = Path("/var/lib/fnm")
    host: str = "0.0.0.0"
    port: int = 6767
    simulation: bool = False
    cookie_secure: bool = False
    session_hours: int = 12
    arp_scan_path: str = "/usr/sbin/arp-scan"
    trusted_proxies: tuple[str, ...] = field(default_factory=tuple)
    names_dhcp_leases: str = ""     # DHCP lease file read by fnm-names ("" = none)
    # Daily backups (fnm-backup.timer) and the record of the last copy a NAS made.
    backup_dir: Path = Path("/var/backups/fnm")
    backup_pull_file: Path = Path("/var/lib/fnm-backup-state/last-pull.json")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "fnm.db"

    @property
    def secrets_path(self) -> Path:
        return self.data_dir / "secrets.json"

    @property
    def setup_code_path(self) -> Path:
        return self.data_dir / "setup-code"

    @property
    def lock_path(self) -> Path:
        return self.data_dir / "scanner.lock"


def _truthy(v: str) -> bool:
    return v.strip().lower() in {"1", "true", "yes", "on"}


def load_config(path: Path | None = None) -> Config:
    path = path or Path(os.environ.get("FNM_CONFIG", DEFAULT_CONFIG_PATH))
    raw: dict = {}
    if path.is_file():
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
    server = raw.get("server", {})
    scanner = raw.get("scanner", {})
    storage = raw.get("storage", {})
    names = raw.get("names", {})
    backup = raw.get("backup", {})

    kwargs = {
        "data_dir": Path(storage.get("data_dir", Config.data_dir)),
        "host": str(server.get("host", Config.host)),
        "port": int(server.get("port", Config.port)),
        "cookie_secure": bool(server.get("cookie_secure", False)),
        "session_hours": int(server.get("session_hours", 12)),
        "trusted_proxies": tuple(server.get("trusted_proxies", [])),
        "simulation": bool(scanner.get("simulation", False)),
        "arp_scan_path": str(scanner.get("arp_scan_path", Config.arp_scan_path)),
        "names_dhcp_leases": str(names.get("dhcp_leases", "")),
        "backup_dir": Path(backup.get("dir", Config.backup_dir)),
        "backup_pull_file": Path(backup.get("pull_file", Config.backup_pull_file)),
    }
    env = os.environ
    if "FNM_DATA_DIR" in env:
        kwargs["data_dir"] = Path(env["FNM_DATA_DIR"])
    if "FNM_HOST" in env:
        kwargs["host"] = env["FNM_HOST"]
    if "FNM_PORT" in env:
        kwargs["port"] = int(env["FNM_PORT"])
    if "FNM_SIMULATION" in env:
        kwargs["simulation"] = _truthy(env["FNM_SIMULATION"])
    if "FNM_COOKIE_SECURE" in env:
        kwargs["cookie_secure"] = _truthy(env["FNM_COOKIE_SECURE"])
    if "FNM_TRUSTED_PROXIES" in env:
        kwargs["trusted_proxies"] = tuple(p.strip() for p in env["FNM_TRUSTED_PROXIES"].split(",") if p.strip())
    return Config(**kwargs)
