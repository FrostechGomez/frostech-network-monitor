"""NetBIOS node status (NBSTAT, RFC 1002 §4.2.17) over unicast UDP 137.

Windows machines, Samba servers and many NAS answer with their name table;
the first unique workstation name (suffix 0x00) is the host name.
"""

from __future__ import annotations

import random
import struct

from .clean import clean_name
from .udp import exchange

PORT = 137
NBSTAT = 0x21


def build_query(txid: int | None = None) -> tuple[int, bytes]:
    txid = random.randint(0, 0xFFFF) if txid is None else txid
    header = struct.pack("!HHHHHH", txid, 0x0000, 1, 0, 0, 0)
    raw = b"*" + b"\x00" * 15
    encoded = bytes(b for c in raw for b in (0x41 + (c >> 4), 0x41 + (c & 0x0F)))
    return txid, header + b"\x20" + encoded + b"\x00" + struct.pack("!HH", NBSTAT, 1)


def parse_response(buf: bytes, txid: int | None = None) -> str | None:
    if len(buf) < 12:
        raise ValueError("short packet")
    rid, flags, _qd, an = struct.unpack("!HHHH", buf[:8])
    if not flags & 0x8000 or an < 1:
        raise ValueError("not an answer")
    if txid is not None and rid != txid:
        raise ValueError("transaction id mismatch")
    off = 12
    # Answer RR name: either a pointer or the 34-byte encoded name.
    if buf[off] & 0xC0 == 0xC0:
        off += 2
    else:
        while off < len(buf) and buf[off] != 0:
            off += 1 + buf[off]
        off += 1
    if off + 11 > len(buf):
        raise ValueError("truncated")
    rtype, = struct.unpack("!H", buf[off:off + 2])
    if rtype != NBSTAT:
        raise ValueError("not NBSTAT")
    off += 10                            # type, class, ttl, rdlength
    count = buf[off]
    off += 1
    for _ in range(count):
        if off + 18 > len(buf):
            raise ValueError("truncated name table")
        name = buf[off:off + 15].decode("ascii", "replace").rstrip(" \x00")
        suffix = buf[off + 15]
        flags, = struct.unpack("!H", buf[off + 16:off + 18])
        off += 18
        if suffix == 0x00 and not flags & 0x8000:      # unique workstation name
            return name
    return None


def lookup(ip: str, timeout: float = 1.0) -> str | None:
    txid, query = build_query()
    return clean_name(exchange(ip, PORT, query, timeout, lambda b: parse_response(b, txid)), ip)
