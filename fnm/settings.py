"""Runtime settings stored as JSON in the ``settings`` table.

Each setting has a default and a validator, so a corrupted value can never
crash the scanner: invalid values fall back to their default.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Callable

from .netutil import is_valid_cidr, is_valid_iface


def _int_range(lo: int, hi: int) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _bool(v: Any) -> bool:
    return isinstance(v, bool)


def _choice(*opts: str) -> Callable[[Any], bool]:
    return lambda v: v in opts


def _opt_iface(v: Any) -> bool:
    return v == "" or (isinstance(v, str) and is_valid_iface(v))


def _opt_cidr(v: Any) -> bool:
    return v == "" or (isinstance(v, str) and is_valid_cidr(v, max_hosts=4096))


def _chat_ids(v: Any) -> bool:
    return isinstance(v, list) and len(v) <= 20 and all(
        isinstance(x, int) and not isinstance(x, bool) for x in v
    )


def _short_str(maxlen: int) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, str) and len(v) <= maxlen


def _host(v: Any) -> bool:
    return isinstance(v, str) and len(v) <= 253 and re.fullmatch(r"[A-Za-z0-9.:\-\[\]]*", v) is not None


def _topic_prefix(v: Any) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_\-]+(/[A-Za-z0-9_\-]+)*", v) is not None \
        and len(v) <= 64


def _name_sources(v: Any) -> bool:
    from .names import SOURCES
    return isinstance(v, list) and len(set(v)) == len(v) and all(x in SOURCES for x in v)


def _event_types(v: Any) -> bool:
    return isinstance(v, list) and all(x in NOTIFIABLE_EVENTS for x in v)


NOTIFIABLE_EVENTS = (
    "device_new",
    "device_offline",
    "device_returned",
    "ip_changed",
    "scan_error",
    "baseline_completed",
    "service_started",
)


@dataclass(frozen=True)
class Spec:
    default: Any
    validate: Callable[[Any], bool]
    public: bool = True


SPECS: dict[str, Spec] = {
    # scanning
    "scan_interval_seconds": Spec(300, _int_range(60, 86400)),
    "scan_timeout_seconds": Spec(60, _int_range(10, 600)),
    "arp_retry": Spec(2, _int_range(1, 5)),
    "arp_timeout_ms": Spec(500, _int_range(100, 5000)),
    "interface": Spec("", _opt_iface),          # "" = auto-detect
    "cidr": Spec("", _opt_cidr),                # "" = derive from interface
    # presence / anti-flapping
    "offline_after_minutes": Spec(15, _int_range(1, 1440)),
    "offline_missed_scans": Spec(2, _int_range(1, 20)),
    "flap_window_minutes": Spec(30, _int_range(5, 1440)),
    "flap_threshold": Spec(4, _int_range(2, 50)),
    "notify_cooldown_minutes": Spec(60, _int_range(0, 1440)),
    # host names (fnm-names)
    "names_enabled": Spec(True, _bool),
    "names_sources": Spec(["dhcp", "mdns", "netbios", "dns"], _name_sources),
    "names_refresh_hours": Spec(6, _int_range(1, 168)),
    # identification (fnm-names): services, model and automatic category
    "identify_enabled": Spec(True, _bool),
    # passive DHCP listening (fnm-dhcp): names and OS that devices announce when they join
    "dhcp_listen": Spec(True, _bool),
    # duplicates: merge a new private-MAC device into its only match without asking
    "merge_auto": Spec(False, _bool),
    # retention
    "events_retention_days": Spec(90, _int_range(7, 3650)),
    "scans_retention_days": Spec(30, _int_range(1, 3650)),
    # lifecycle
    "baseline_done": Spec(False, _bool),
    "language": Spec("es", _choice("es", "en")),
    # notifications (non-secret parts)
    "notify_events": Spec(
        ["device_new", "ip_changed", "scan_error", "baseline_completed"], _event_types
    ),
    "notify_offline_for": Spec("approved", _choice("none", "approved", "all")),
    "telegram_enabled": Spec(False, _bool),
    "telegram_allowed_chat_ids": Spec([], _chat_ids),
    "email_enabled": Spec(False, _bool),
    "smtp_host": Spec("", _short_str(255)),
    "smtp_port": Spec(587, _int_range(1, 65535)),
    "smtp_security": Spec("starttls", _choice("starttls", "ssl", "none")),
    "smtp_username": Spec("", _short_str(255)),
    "smtp_from": Spec("", _short_str(255)),
    "smtp_to": Spec("", _short_str(1024)),
    # Home Assistant (MQTT); the password lives in secrets.json
    "ha_enabled": Spec(False, _bool),
    "ha_host": Spec("", _host),
    "ha_port": Spec(1883, _int_range(1, 65535)),
    "ha_tls": Spec(False, _bool),
    "ha_tls_verify": Spec(True, _bool),
    "ha_username": Spec("", _short_str(128)),
    "ha_discovery_prefix": Spec("homeassistant", _topic_prefix),
    "ha_publish": Spec("approved", _choice("approved", "all", "selected")),
    # router client list (fnm.router, read only); the password lives in secrets.json
    "router_enabled": Spec(False, _bool),
    "router_kind": Spec("openwrt", _choice("openwrt", "mikrotik", "fritzbox", "unifi")),
    "router_host": Spec("", _host),
    "router_port": Spec(0, _int_range(0, 65535)),             # 0 = the kind's default
    "router_username": Spec("", _short_str(128)),
    "router_site": Spec("default", _short_str(64)),
    "router_interval_minutes": Spec(5, _int_range(1, 1440)),
}


class SettingsError(ValueError):
    pass


def get_all(conn: sqlite3.Connection) -> dict[str, Any]:
    stored = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}
    out: dict[str, Any] = {}
    for key, spec in SPECS.items():
        value = spec.default
        if key in stored:
            try:
                candidate = json.loads(stored[key])
                if spec.validate(candidate):
                    value = candidate
            except (ValueError, TypeError):
                pass
        out[key] = value
    return out


def get(conn: sqlite3.Connection, key: str) -> Any:
    return get_all(conn)[key]


def update(conn: sqlite3.Connection, changes: dict[str, Any]) -> dict[str, Any]:
    """Validate and persist ``changes``. Returns the dict of effectively changed keys."""
    current = get_all(conn)
    applied: dict[str, Any] = {}
    for key, value in changes.items():
        spec = SPECS.get(key)
        if spec is None:
            raise SettingsError(f"unknown setting: {key}")
        if not spec.validate(value):
            raise SettingsError(f"invalid value for {key}")
        if current[key] != value:
            applied[key] = value
    for key, value in applied.items():
        conn.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )
    return applied
