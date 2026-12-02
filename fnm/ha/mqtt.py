"""A minimal, publish-only MQTT 3.1.1 client.

FNM only needs to *send* retained discovery/state messages to the user's
broker, so this implements CONNECT (user/password, last will), PUBLISH with
QoS 0/1, PINGREQ and DISCONNECT — nothing that receives messages from the
broker besides their acknowledgements. Standard library only; TLS through
:mod:`ssl` with certificate verification on by default.
"""

from __future__ import annotations

import socket
import ssl
import struct
import threading
import time

from ..notify import net

CONNACK_ERRORS = {
    1: "unacceptable protocol version", 2: "client id rejected", 3: "server unavailable",
    4: "bad username or password", 5: "not authorized",
}
MAX_PAYLOAD = 256 * 1024


class MQTTError(Exception):
    pass


def varint(n: int) -> bytes:
    out = bytearray()
    while True:
        byte, n = n % 128, n // 128
        out.append(byte | (0x80 if n else 0))
        if not n:
            return bytes(out)


def mqtt_str(s: str | bytes) -> bytes:
    b = s.encode("utf-8") if isinstance(s, str) else s
    if len(b) > 0xFFFF:
        raise MQTTError("string too long")
    return struct.pack("!H", len(b)) + b


def connect_packet(client_id: str, *, username: str | None = None, password: str | None = None,
                   keepalive: int = 60, will: tuple[str, bytes, bool] | None = None) -> bytes:
    flags = 0x02                                    # clean session
    payload = mqtt_str(client_id)
    if will:
        topic, message, retain = will
        flags |= 0x04 | 0x08 | (0x20 if retain else 0)   # will, QoS 1, retain
        payload += mqtt_str(topic) + mqtt_str(message)
    if username:
        flags |= 0x80
        payload += mqtt_str(username)
        if password:
            flags |= 0x40
            payload += mqtt_str(password)
    var = mqtt_str("MQTT") + bytes([4, flags]) + struct.pack("!H", keepalive)
    body = var + payload
    return bytes([0x10]) + varint(len(body)) + body


def publish_packet(topic: str, payload: bytes, *, qos: int = 0, retain: bool = False,
                   packet_id: int = 0) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise MQTTError("payload too large")
    header = 0x30 | (qos << 1) | (1 if retain else 0)
    body = mqtt_str(topic) + (struct.pack("!H", packet_id) if qos else b"") + payload
    return bytes([header]) + varint(len(body)) + body


class Client:
    def __init__(self, host: str, port: int = 1883, *, client_id: str, username: str | None = None,
                 password: str | None = None, tls: bool = False, tls_verify: bool = True,
                 keepalive: int = 60, timeout: float = 10.0,
                 will: tuple[str, bytes, bool] | None = None):
        self.host, self.port = host, port
        self.client_id, self.username, self.password = client_id, username, password
        self.tls, self.tls_verify = tls, tls_verify
        self.keepalive, self.timeout, self.will = keepalive, timeout, will
        self.sock: socket.socket | None = None
        self._pid = 0
        self._lock = threading.Lock()
        self.last_io = 0.0

    # ---- connection ------------------------------------------------------
    def connect(self) -> None:
        sock = net.create_connection(self.host, self.port, timeout=self.timeout)
        try:
            sock.settimeout(self.timeout)
            if self.tls:
                ctx = ssl.create_default_context()
                if not self.tls_verify:
                    ctx.check_hostname = False
                    ctx.verify_mode = ssl.CERT_NONE
                sock = ctx.wrap_socket(sock, server_hostname=self.host)
            self.sock = sock
            self._send(connect_packet(self.client_id, username=self.username, password=self.password,
                                      keepalive=self.keepalive, will=self.will))
            ptype, body = self._read()
            if ptype != 0x20 or len(body) != 2:
                raise MQTTError("unexpected reply to CONNECT")
            if body[1]:
                raise MQTTError(CONNACK_ERRORS.get(body[1], f"connection refused ({body[1]})"))
        except BaseException:
            self.close(graceful=False)
            raise

    def close(self, graceful: bool = True) -> None:
        sock, self.sock = self.sock, None
        if sock is None:
            return
        try:
            if graceful:
                sock.sendall(b"\xe0\x00")
        except OSError:
            pass
        finally:
            sock.close()

    @property
    def connected(self) -> bool:
        return self.sock is not None

    # ---- wire ------------------------------------------------------------
    def _send(self, data: bytes) -> None:
        if self.sock is None:
            raise MQTTError("not connected")
        try:
            self.sock.sendall(data)
        except OSError as exc:
            self.close(graceful=False)
            raise MQTTError(f"send failed: {exc}") from None
        self.last_io = time.monotonic()

    def _recv(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            try:
                chunk = self.sock.recv(n - len(buf)) if self.sock else b""
            except (OSError, socket.timeout) as exc:
                self.close(graceful=False)
                raise MQTTError(f"receive failed: {exc}") from None
            if not chunk:
                self.close(graceful=False)
                raise MQTTError("connection closed by broker")
            buf += chunk
        return buf

    def _read(self) -> tuple[int, bytes]:
        first = self._recv(1)[0]
        length, mult = 0, 1
        for _ in range(4):
            b = self._recv(1)[0]
            length += (b & 0x7F) * mult
            if not b & 0x80:
                break
            mult *= 128
        else:
            raise MQTTError("bad remaining length")
        if length > 65536:
            raise MQTTError("packet too large")
        return first & 0xF0, self._recv(length) if length else b""

    def _wait(self, ptype: int, packet_id: int | None = None) -> None:
        while True:
            t, body = self._read()
            if t == ptype and (packet_id is None or body[:2] == struct.pack("!H", packet_id)):
                return
            # Anything else (a late PINGRESP, a PUBACK we stopped waiting for) is ignored.

    # ---- API -------------------------------------------------------------
    def publish(self, topic: str, payload: bytes | str, *, retain: bool = False, qos: int = 0) -> None:
        data = payload.encode("utf-8") if isinstance(payload, str) else payload
        with self._lock:
            pid = 0
            if qos:
                self._pid = self._pid % 0xFFFF + 1
                pid = self._pid
            self._send(publish_packet(topic, data, qos=qos, retain=retain, packet_id=pid))
            if qos:
                self._wait(0x40, pid)

    def ping(self) -> None:
        with self._lock:
            self._send(b"\xc0\x00")
            self._wait(0xD0)
