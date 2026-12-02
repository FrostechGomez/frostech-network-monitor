"""``fnm-dhcp``: listen for DHCP client broadcasts and remember what each MAC says.

Runs as its own systemd service (user ``fnm-scan``, only ``CAP_NET_RAW``, no IP
traffic at all). It opens one ``AF_PACKET`` socket on the scan interface with a
kernel BPF filter that only lets IPv4 UDP datagrams to port 67 through, parses
them (:mod:`fnm.dhcp.packet`) and upserts ``dhcp_clients``. It never sends
anything. ``fnm-names`` and the scanner copy the data onto devices.
"""

from __future__ import annotations

import ctypes
import fcntl
import json
import logging
import os
import select
import signal
import socket
import sqlite3
import struct
import sys
import time

from .. import __version__
from .. import settings as settings_mod
from ..config import load_config
from ..db import connect, init_db, now, transaction
from ..netutil import resolve_target
from . import store
from .packet import ETH_P_IP, parse_frame

log = logging.getLogger("fnm.dhcp")

SO_ATTACH_FILTER = 26
STATE_EVERY = 60          # write the heartbeat at most once a minute
SETTINGS_EVERY = 30

# tcpdump -dd 'ip and udp dst port 67' (Ethernet): accept IPv4 UDP to port 67, no fragments.
BPF = [
    (0x28, 0, 0, 0x0000000C),
    (0x15, 0, 8, 0x00000800),
    (0x30, 0, 0, 0x00000017),
    (0x15, 0, 6, 0x00000011),
    (0x28, 0, 0, 0x00000014),
    (0x45, 4, 0, 0x00001FFF),
    (0xB1, 0, 0, 0x0000000E),
    (0x48, 0, 0, 0x00000010),
    (0x15, 0, 1, 0x00000043),
    (0x06, 0, 0, 0x00040000),
    (0x06, 0, 0, 0x00000000),
]


def _attach_filter(sock: socket.socket) -> None:
    raw = b"".join(struct.pack("HBBI", *ins) for ins in BPF)
    buf = ctypes.create_string_buffer(raw)
    prog = struct.pack("HL", len(BPF), ctypes.addressof(buf))
    sock.setsockopt(socket.SOL_SOCKET, SO_ATTACH_FILTER, prog)


def open_socket(iface: str) -> socket.socket:
    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETH_P_IP))
    try:
        _attach_filter(sock)
        sock.bind((iface, ETH_P_IP))
    except BaseException:
        sock.close()
        raise
    sock.setblocking(False)
    return sock


def set_state(conn: sqlite3.Connection, **fields) -> None:
    row = conn.execute("SELECT value FROM meta WHERE key='dhcp_state'").fetchone()
    state = json.loads(row["value"]) if row else {}
    state.update(fields, heartbeat_at=now())
    conn.execute("INSERT INTO meta(key, value) VALUES ('dhcp_state', ?)"
                 " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(state),))


def get_state(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT value FROM meta WHERE key='dhcp_state'").fetchone()
    try:
        return json.loads(row["value"]) if row else {}
    except ValueError:
        return {}


class Listener:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.stop = False
        self.sock: socket.socket | None = None
        self.iface: str | None = None
        self.packets = 0
        self.stored = 0
        self.last_packet_at: int | None = None

    def handle(self, frame: bytes, ts: int | None = None) -> bool:
        obs = parse_frame(frame)
        if obs is None:
            return False
        self.packets += 1
        ts = ts or now()
        self.last_packet_at = ts
        with transaction(self.conn):
            written = store.record(self.conn, obs, ts)
        if written:
            self.stored += 1
            log.info("dhcp %s from %s: name=%s client=%s", obs.msg_type, obs.mac,
                     obs.hostname or "-", obs.vendor_class or "-")
        return written

    def _wanted(self) -> tuple[bool, str | None]:
        cfg = settings_mod.get_all(self.conn)
        if not cfg["dhcp_listen"]:
            return False, None
        iface, _ = resolve_target(cfg["interface"], cfg["cidr"])
        return True, iface

    def _close(self) -> None:
        if self.sock is not None:
            self.sock.close()
            self.sock, self.iface = None, None

    def loop(self) -> None:
        set_state(self.conn, status="starting", pid=os.getpid(), version=__version__)
        next_settings = next_state = 0.0
        while not self.stop:
            t = time.monotonic()
            if t >= next_settings:
                next_settings = t + SETTINGS_EVERY
                try:
                    enabled, iface = self._wanted()
                    if not enabled:
                        self._close()
                        set_state(self.conn, status="disabled", iface=None, error=None)
                    elif iface != self.iface:
                        self._close()
                        self.sock, self.iface = open_socket(iface), iface
                        log.info("listening for DHCP on %s", iface)
                        set_state(self.conn, status="listening", iface=iface, error=None)
                except (OSError, LookupError, sqlite3.Error) as exc:
                    self._close()
                    log.warning("dhcp listener: %s", exc)
                    try:
                        set_state(self.conn, status="error", error=str(exc)[:300])
                    except sqlite3.Error:
                        pass
            if self.sock is None:
                time.sleep(1)
                continue
            ready, _, _ = select.select([self.sock], [], [], 1.0)
            if ready:
                try:
                    while True:
                        frame = self.sock.recv(2048)
                        try:
                            self.handle(frame)
                        except sqlite3.Error as exc:       # busy database: drop this one
                            log.warning("dhcp store failed: %s", exc)
                except BlockingIOError:
                    pass
                except OSError as exc:
                    log.warning("dhcp socket: %s", exc)
                    self._close()
            if time.monotonic() >= next_state:
                next_state = time.monotonic() + STATE_EVERY
                try:
                    set_state(self.conn, status="listening", iface=self.iface, packets=self.packets,
                              stored=self.stored, last_packet_at=self.last_packet_at)
                except sqlite3.Error:
                    pass
        self._close()
        set_state(self.conn, status="stopped")


def main() -> int:
    logging.basicConfig(level=os.environ.get("FNM_LOG_LEVEL", "INFO"),
                        format="%(levelname)s %(name)s: %(message)s")
    if not hasattr(socket, "AF_PACKET"):
        log.error("fnm-dhcp needs Linux (AF_PACKET sockets)")
        return 1
    cfg = load_config()
    if cfg.simulation:
        log.info("simulation mode: nothing to listen to")
        return 0
    os.umask(0o007)
    lock = open(cfg.data_dir / "dhcp.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.error("another fnm-dhcp instance is already running")
        return 1
    conn = connect(cfg.db_path)
    init_db(conn)
    listener = Listener(conn)

    def _stop(*_):
        listener.stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    listener.loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
