"""0.4 · Home Assistant: MQTT encoding against a fake broker, discovery and cleanup."""

import json
import socket
import struct
import threading

import pytest

from fnm import devices as dev_ops
from fnm import settings
from fnm.arpscan import Host
from fnm.engine import apply_scan
from fnm.ha import bridge, mqtt
from fnm.secrets_store import SecretStore

A = Host("192.168.1.10", "00:11:22:33:44:0a", "Vendor A")
B = Host("192.168.1.11", "00:11:22:33:44:0b", "Vendor B")


def read_packet(sock):
    first = sock.recv(1)
    if not first:
        return None, b""
    length, mult = 0, 1
    while True:
        b = sock.recv(1)[0]
        length += (b & 0x7F) * mult
        if not b & 0x80:
            break
        mult *= 128
    body = b""
    while len(body) < length:
        body += sock.recv(length - len(body))
    return first[0], body


class Broker:
    """Single-threaded fake MQTT 3.1.1 broker on 127.0.0.1 that records what it gets."""

    def __init__(self, connack_rc=0):
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen()
        self.port = self.srv.getsockname()[1]
        self.rc = connack_rc
        self.connects: list[bytes] = []
        self.retained: dict[str, bytes] = {}
        self.messages: list[tuple[str, bytes, bool, int]] = []
        self.pings = 0
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._client, args=(conn,), daemon=True).start()

    def _client(self, conn):
        with conn:
            while True:
                try:
                    h, body = read_packet(conn)
                except OSError:
                    return
                if h is None:
                    return
                t = h & 0xF0
                if t == 0x10:
                    self.connects.append(body)
                    conn.sendall(bytes([0x20, 2, 0, self.rc]))
                    if self.rc:
                        return
                elif t == 0x30:
                    qos, retain = (h >> 1) & 3, bool(h & 1)
                    n = struct.unpack("!H", body[:2])[0]
                    topic = body[2:2 + n].decode()
                    off = 2 + n
                    pid = body[off:off + 2] if qos else b""
                    payload = body[off + len(pid):]
                    # Record before acknowledging, so the test sees it once publish() returns.
                    self.messages.append((topic, payload, retain, qos))
                    if retain:
                        if payload:
                            self.retained[topic] = payload
                        else:
                            self.retained.pop(topic, None)
                    if qos:
                        conn.sendall(b"\x40\x02" + pid)
                elif t == 0xC0:
                    self.pings += 1
                    conn.sendall(b"\xd0\x00")
                elif t == 0xE0:
                    return

    def close(self):
        self.srv.close()


@pytest.fixture
def broker():
    b = Broker()
    yield b
    b.close()


# ---------------------------------------------------------------- wire format
def test_varint_and_packets():
    assert mqtt.varint(0) == b"\x00" and mqtt.varint(127) == b"\x7f"
    assert mqtt.varint(128) == b"\x80\x01" and mqtt.varint(16383) == b"\xff\x7f"
    assert mqtt.varint(2097151) == b"\xff\xff\x7f"
    p = mqtt.connect_packet("fnm", username="u", password="p", keepalive=60,
                            will=("fnm/status", b"offline", True))
    assert p[0] == 0x10
    body = p[2:]
    assert body[:6] == b"\x00\x04MQTT" and body[6] == 4
    assert body[7] == 0x80 | 0x40 | 0x20 | 0x08 | 0x04 | 0x02
    pub = mqtt.publish_packet("a/b", b"x", qos=1, retain=True, packet_id=7)
    assert pub == b"\x33\x08\x00\x03a/b\x00\x07x"
    with pytest.raises(mqtt.MQTTError):
        mqtt.publish_packet("t", b"x" * (mqtt.MAX_PAYLOAD + 1))


def test_client_against_fake_broker(broker):
    c = mqtt.Client("127.0.0.1", broker.port, client_id="t", username="u", password="secret",
                    will=("fnm/status", b"offline", True), timeout=2)
    c.connect()
    c.publish("x/retained", "hola", retain=True, qos=1)
    c.publish("x/plain", b"1")
    c.ping()
    c.close()
    assert b"secret" in broker.connects[0]
    assert ("x/retained", "hola".encode(), True, 1) in broker.messages
    assert broker.pings == 1


def test_client_reports_refused_login():
    b = Broker(connack_rc=4)
    try:
        c = mqtt.Client("127.0.0.1", b.port, client_id="t", timeout=2)
        with pytest.raises(mqtt.MQTTError, match="bad username or password"):
            c.connect()
        assert not c.connected
    finally:
        b.close()


# ---------------------------------------------------------------- bridge
def make_bridge(cfg, conn, broker, **changes):
    secrets = SecretStore(cfg.secrets_path)
    secrets.set("mqtt_password", "pw")
    settings.update(conn, {"ha_enabled": True, "ha_host": "127.0.0.1", "ha_port": broker.port,
                           **changes})
    return bridge.HomeAssistant(lambda: conn, secrets)


def tracker(prefix, mac):
    return f"{prefix}/device_tracker/{bridge.key_of(mac)}/config"


def test_publishes_approved_devices_and_follows_presence(cfg, conn, broker):
    apply_scan(conn, [A, B], ts=1000)
    a = conn.execute("SELECT id FROM devices WHERE mac=?", (A.mac,)).fetchone()[0]
    dev_ops.set_trust(conn, a, "approved", "user:t")
    ha = make_bridge(cfg, conn, broker)
    ha.step()
    assert ha.state == "connected"
    r = broker.retained
    assert r["fnm/status"] == b"online"
    cfg_a = json.loads(r[tracker("homeassistant", A.mac)])
    assert cfg_a["unique_id"] == bridge.key_of(A.mac)
    assert cfg_a["device"]["connections"] == [["mac", A.mac]]
    assert r[cfg_a["state_topic"]] == b"home"
    assert json.loads(r[cfg_a["json_attributes_topic"]])["ip"] == A.ip
    assert tracker("homeassistant", B.mac) not in r                # pending: not published
    assert "homeassistant/sensor/fnm_pending/config" in r
    assert json.loads(r["fnm/stats"])["pending"] == 1

    # A goes away -> not_home; B is forced on per device.
    settings.update(conn, {"offline_missed_scans": 1, "offline_after_minutes": 1})
    apply_scan(conn, [B], ts=2000)
    b = conn.execute("SELECT id FROM devices WHERE mac=?", (B.mac,)).fetchone()[0]
    dev_ops.set_ha_publish(conn, b, 1, "user:t")
    ha.step()
    assert r[cfg_a["state_topic"]] == b"not_home"
    assert tracker("homeassistant", B.mac) in r
    # ...and off again: its entity is removed.
    dev_ops.set_ha_publish(conn, b, 0, "user:t")
    ha.step()
    assert tracker("homeassistant", B.mac) not in r
    assert ha.status()["published"] == 1


def test_disabling_removes_every_entity(cfg, conn, broker):
    apply_scan(conn, [A], ts=1000)
    ha = make_bridge(cfg, conn, broker, ha_publish="all")
    ha.step()
    assert tracker("homeassistant", A.mac) in broker.retained
    settings.update(conn, {"ha_enabled": False})
    ha.step()
    left = [t for t in broker.retained if t.startswith("homeassistant/")]
    assert left == [] and broker.retained.get("fnm/status") == b"offline"
    assert ha.state == "disabled" and ha.client is None


def test_cleanup_after_restart_while_disabled(cfg, conn, broker):
    apply_scan(conn, [A], ts=1000)
    ha = make_bridge(cfg, conn, broker, ha_publish="all")
    ha.step()
    ha.client.close()
    settings.update(conn, {"ha_enabled": False})
    fresh = bridge.HomeAssistant(lambda: conn, SecretStore(cfg.secrets_path))   # FNM restarted
    fresh.step()
    assert not [t for t in broker.retained if t.startswith("homeassistant/")]
    fresh.step()                                       # nothing left to clean: no reconnect
    assert fresh.client is None


def test_should_publish_rules():
    assert bridge.should_publish({"trust": "approved", "ha_publish": None}, "approved")
    assert not bridge.should_publish({"trust": "pending", "ha_publish": None}, "approved")
    assert bridge.should_publish({"trust": "pending", "ha_publish": None}, "all")
    assert not bridge.should_publish({"trust": "approved", "ha_publish": None}, "selected")
    assert bridge.should_publish({"trust": "pending", "ha_publish": 1}, "selected")
    assert not bridge.should_publish({"trust": "approved", "ha_publish": 0}, "all")


def test_settings_validation(conn):
    for bad in ({"ha_host": "evil host"}, {"ha_discovery_prefix": "a/+/#"},
                {"ha_discovery_prefix": "/x"}, {"ha_publish": "some"}):
        with pytest.raises(settings.SettingsError):
            settings.update(conn, bad)
    settings.update(conn, {"ha_host": "mqtt.lan", "ha_discovery_prefix": "ha/test"})
