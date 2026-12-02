"""Publish FNM's inventory to Home Assistant through MQTT discovery.

Runs as a background thread of ``fnm-web`` (which already has network access
and keeps the secrets); the scanner is untouched. For each *published* device
it announces a ``device_tracker`` (``home`` / ``not_home``) with its IP, MAC,
host name and trust as attributes, plus a few FNM sensors (online, total,
pending review, suspicious, last new device). All discovery and state
messages are retained, so Home Assistant has them right after it restarts.

What is published: by default only **approved** devices (``ha_publish``
setting), overridable per device (``devices.ha_publish``: 1 always, 0 never).
Turning the integration off removes every entity it created (empty retained
config). The list of entities announced is kept in ``meta`` so that also works
after a restart.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from typing import Callable

from .. import __version__
from .. import devices as dev_ops
from .. import settings as settings_mod
from ..notify.messages import device_label
from ..secrets_store import SecretStore
from .mqtt import Client, MQTTError

log = logging.getLogger("fnm.ha")

BASE = "fnm"
AVAILABILITY = f"{BASE}/status"
STATS_TOPIC = f"{BASE}/stats"
SENSORS = {   # key -> (icon, unit)
    "online": ("mdi:lan-connect", "devices"),
    "total": ("mdi:devices", "devices"),
    "pending": ("mdi:help-network", "devices"),
    "suspicious": ("mdi:alert-octagon", "devices"),
    "last_new": ("mdi:new-box", None),
}
SENSOR_NAMES = {
    "es": {"online": "Dispositivos en línea", "total": "Dispositivos detectados",
           "pending": "Pendientes de revisión", "suspicious": "Sospechosos", "last_new": "Último dispositivo nuevo"},
    "en": {"online": "Devices online", "total": "Devices detected",
           "pending": "Pending review", "suspicious": "Suspicious", "last_new": "Last new device"},
}
WATCHED = ("device_new", "device_offline", "device_returned", "ip_changed", "trust_changed",
           "device_updated", "device_deleted", "device_merged", "device_classified",
           "hostname_changed", "settings_changed")
STATS_EVERY = 60
PING_EVERY = 30
META_KEY = "ha_published"


def should_publish(dev: dict, mode: str) -> bool:
    if dev.get("ha_publish") is not None:
        return bool(dev["ha_publish"])
    return mode == "all" or (mode == "approved" and dev.get("trust") == "approved")


def key_of(mac: str) -> str:
    return "fnm_" + mac.replace(":", "").lower()


class HomeAssistant:
    def __init__(self, conn_factory: Callable[[], sqlite3.Connection], secrets: SecretStore,
                 simulation: bool = False, client_factory: Callable[..., Client] = Client):
        self.conn_factory = conn_factory
        self.secrets = secrets
        self.simulation = simulation
        self.client_factory = client_factory
        self.client: Client | None = None
        self.state = "disabled"
        self.last_error: str | None = None
        self.connected_at: int | None = None
        self._conf: tuple | None = None
        self._last_event = 0
        self._last_stats = 0.0
        self._stop = threading.Event()
        self._wake = threading.Event()

    # ---- status / config -------------------------------------------------
    def status(self) -> dict:
        return {"state": self.state, "last_error": self.last_error, "connected_at": self.connected_at,
                "published": len(self._announced(self.conn_factory()))}

    def _config(self, cfg: dict) -> tuple:
        return (cfg["ha_host"], cfg["ha_port"], cfg["ha_tls"], cfg["ha_tls_verify"],
                cfg["ha_username"], self.secrets.get("mqtt_password"), cfg["ha_discovery_prefix"])

    def _client(self, conf: tuple, client_id: str = "fnm") -> Client:
        host, port, tls, verify, user, password, _prefix = conf
        return self.client_factory(host, port, client_id=client_id, username=user or None,
                                   password=password or None, tls=tls, tls_verify=verify,
                                   will=(AVAILABILITY, b"offline", True))

    def test(self) -> None:
        """Connect and disconnect once with the saved settings (raises on failure)."""
        cfg = settings_mod.get_all(self.conn_factory())
        if not cfg["ha_host"]:
            raise MQTTError("broker not configured")
        c = self._client(self._config(cfg), client_id="fnm-test")
        c.connect()
        c.close()

    # ---- announced entities (persisted) ----------------------------------
    def _announced(self, conn: sqlite3.Connection) -> set[str]:
        row = conn.execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
        try:
            return set(json.loads(row["value"])) if row else set()
        except ValueError:
            return set()

    def _save_announced(self, conn: sqlite3.Connection, keys: set[str]) -> None:
        conn.execute("INSERT INTO meta(key, value) VALUES (?, ?)"
                     " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (META_KEY, json.dumps(sorted(keys))))

    # ---- payloads ----------------------------------------------------------
    def _server_device(self) -> dict:
        return {"identifiers": ["fnm_server"], "name": "Frostech Network Monitor",
                "manufacturer": "Frostech", "model": "FNM", "sw_version": __version__}

    def _device_messages(self, dev: dict, prefix: str, lang: str) -> list[tuple[str, str]]:
        key = key_of(dev["mac"])
        name = device_label(dev, lang)
        config = {
            "name": None,                       # entity takes the device's name
            "unique_id": key,
            "object_id": key,
            "state_topic": f"{BASE}/device/{key}/state",
            "json_attributes_topic": f"{BASE}/device/{key}/attributes",
            "payload_home": "home", "payload_not_home": "not_home",
            "source_type": "router",
            "availability_topic": AVAILABILITY,
            "device": {"identifiers": [key], "name": name, "connections": [["mac", dev["mac"]]],
                       "via_device": "fnm_server",
                       **({"manufacturer": dev.get("manufacturer") or dev["vendor"]}
                          if (dev.get("manufacturer") or dev.get("vendor")) else {}),
                       **({"model": dev["model"]} if dev.get("model") else {})},
        }
        attrs = {"ip": dev["ip"], "mac": dev["mac"], "host_name": dev.get("hostname"),
                 "category": dev["category"], "trust": dev["trust"], "last_seen": dev["last_seen"],
                 "fnm_id": dev["id"]}
        if dev.get("ip"):
            attrs["ip_address"] = dev["ip"]
        state = "home" if dev["presence"] == "online" else "not_home"
        return [(f"{prefix}/device_tracker/{key}/config", json.dumps(config, ensure_ascii=False)),
                (config["json_attributes_topic"], json.dumps(attrs, ensure_ascii=False)),
                (config["state_topic"], state)]

    def _sensor_messages(self, prefix: str, lang: str) -> list[tuple[str, str]]:
        out = []
        names = SENSOR_NAMES.get(lang, SENSOR_NAMES["en"])
        for key, (icon, unit) in SENSORS.items():
            cfg = {"name": names[key], "unique_id": f"fnm_{key}", "object_id": f"fnm_{key}",
                   "state_topic": STATS_TOPIC, "value_template": "{{ value_json.%s }}" % key,
                   "icon": icon, "availability_topic": AVAILABILITY, "device": self._server_device()}
            if unit:
                cfg["unit_of_measurement"] = unit
                cfg["state_class"] = "measurement"
            out.append((f"{prefix}/sensor/fnm_{key}/config", json.dumps(cfg, ensure_ascii=False)))
        return out

    def _stats(self, conn: sqlite3.Connection, lang: str) -> str:
        s = dev_ops.summary(conn)
        row = conn.execute("SELECT * FROM devices ORDER BY first_seen DESC, id DESC LIMIT 1").fetchone()
        return json.dumps({"online": s["online"], "total": s["total"], "pending": s["pending"],
                           "suspicious": s["suspicious"],
                           "last_new": device_label(dict(row), lang) if row else "—"},
                          ensure_ascii=False)

    # ---- publishing --------------------------------------------------------
    def _pub(self, topic: str, payload: str, retain: bool = True) -> None:
        assert self.client is not None
        self.client.publish(topic, payload, retain=retain, qos=1 if retain else 0)

    def _remove(self, keys: set[str], prefix: str) -> None:
        for key in keys:
            self._pub(f"{prefix}/device_tracker/{key}/config", "")
            self._pub(f"{BASE}/device/{key}/state", "")
            self._pub(f"{BASE}/device/{key}/attributes", "")

    def sync(self, conn: sqlite3.Connection, cfg: dict, device_ids: set[int] | None = None) -> None:
        """Publish every device (``device_ids=None``) or just some, removing unpublished ones."""
        prefix, lang, mode = cfg["ha_discovery_prefix"], cfg["language"], cfg["ha_publish"]
        announced = self._announced(conn)
        if device_ids is None:
            rows = conn.execute("SELECT * FROM devices").fetchall()
        else:
            marks = ",".join("?" * len(device_ids))
            rows = conn.execute(f"SELECT * FROM devices WHERE id IN ({marks})", tuple(device_ids)).fetchall()
        keep: set[str] = set()
        for r in rows:
            dev = dict(r)
            if should_publish(dev, mode):
                for topic, payload in self._device_messages(dev, prefix, lang):
                    self._pub(topic, payload)
                keep.add(key_of(dev["mac"]))
        if device_ids is None:
            gone = announced - keep
            now_announced = keep
        else:
            touched = {key_of(dict(r)["mac"]) for r in rows}
            gone = (announced & touched) - keep
            now_announced = (announced - gone) | keep
        self._remove(gone, prefix)
        self._save_announced(conn, now_announced)

    def _full(self, conn: sqlite3.Connection, cfg: dict) -> None:
        self._pub(AVAILABILITY, "online")
        for topic, payload in self._sensor_messages(cfg["ha_discovery_prefix"], cfg["language"]):
            self._pub(topic, payload)
        self.sync(conn, cfg)
        self._pub(STATS_TOPIC, self._stats(conn, cfg["language"]))
        self._last_stats = time.monotonic()

    def clear(self, conn: sqlite3.Connection, prefix: str) -> None:
        """Remove every entity FNM announced (integration turned off)."""
        self._remove(self._announced(conn), prefix)
        for key in SENSORS:
            self._pub(f"{prefix}/sensor/fnm_{key}/config", "")
        self._pub(STATS_TOPIC, "")
        self._pub(AVAILABILITY, "offline")
        self._save_announced(conn, set())

    def _disconnect(self) -> None:
        if self.client is not None:
            try:
                self._pub(AVAILABILITY, "offline")
            except MQTTError:
                pass
            self.client.close()
        self.client, self.connected_at = None, None

    # ---- one step of the loop ---------------------------------------------
    def step(self) -> None:
        conn = self.conn_factory()
        cfg = settings_mod.get_all(conn)
        enabled = cfg["ha_enabled"] and bool(cfg["ha_host"])
        conf = self._config(cfg) if enabled else None

        if self.client is not None and conf != self._conf:
            old_prefix = self._conf[-1]  # type: ignore[index]
            if not enabled or old_prefix != cfg["ha_discovery_prefix"]:
                # Turned off (or moved): take our entities out of Home Assistant first.
                self.clear(conn, old_prefix)
            self._disconnect()
        if not enabled:
            if self._announced(conn) and cfg["ha_host"]:
                # Turned off while disconnected (or FNM restarted): clean up once.
                self.client = self._client(self._config(cfg))
                self._conf = self._config(cfg)
                self.client.connect()
                self.clear(conn, cfg["ha_discovery_prefix"])
                self._disconnect()
            self.state, self.last_error = "disabled", None
            return

        if self.client is None:
            self.state = "connecting"
            self.client = self._client(conf)        # type: ignore[arg-type]
            self._conf = conf
            self.client.connect()
            self.connected_at = int(time.time())
            self._last_event = conn.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
            self._full(conn, cfg)
            self.state, self.last_error = "connected", None
            log.info("home assistant: connected to %s:%s", cfg["ha_host"], cfg["ha_port"])
            return

        marks = ",".join("?" * len(WATCHED))
        rows = conn.execute(
            f"SELECT id, type, device_id, data FROM events WHERE id>? AND type IN ({marks}) ORDER BY id",
            (self._last_event, *WATCHED)).fetchall()
        if rows:
            self._last_event = rows[-1]["id"]
            if any(r["type"] in ("device_deleted", "device_merged", "settings_changed") for r in rows):
                self._full(conn, cfg)
            else:
                self.sync(conn, cfg, {r["device_id"] for r in rows if r["device_id"]})
                self._pub(STATS_TOPIC, self._stats(conn, cfg["language"]))
                self._last_stats = time.monotonic()
        elif time.monotonic() - self._last_stats >= STATS_EVERY:
            self._pub(STATS_TOPIC, self._stats(conn, cfg["language"]))
            self._last_stats = time.monotonic()
        elif time.monotonic() - self.client.last_io >= PING_EVERY:
            self.client.ping()

    # ---- thread ------------------------------------------------------------
    def start(self) -> None:
        threading.Thread(target=self._loop, name="fnm-ha", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        backoff = 5
        while not self._stop.is_set():
            delay = 3
            try:
                self.step()
                backoff = 5
            except (MQTTError, OSError) as exc:
                self.state, self.last_error = "error", str(exc)[:200]
                log.warning("home assistant: %s", exc)
                if self.client is not None:
                    self.client.close(graceful=False)
                self.client = None
                delay, backoff = backoff, min(backoff * 2, 300)
            except Exception:  # keep the thread alive no matter what
                log.exception("home assistant bridge error")
                delay = 30
            self._wake.wait(delay)
            self._wake.clear()
        self._disconnect()
