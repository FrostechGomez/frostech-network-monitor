"""Minimal DNS wire format: build a PTR query and read PTR answers.

Enough for reverse lookups over unicast DNS and mDNS. No compression on
output; compression pointers are followed (with a loop guard) on input.
"""

from __future__ import annotations

import random
import struct

PTR = 12
CLASS_IN = 1


class DNSFormatError(ValueError):
    pass


def reverse_name(ip: str) -> str:
    return ".".join(reversed(ip.split("."))) + ".in-addr.arpa"


def build_query(name: str, qtype: int = PTR, txid: int | None = None,
                unicast_response: bool = False) -> tuple[int, bytes]:
    txid = random.randint(0, 0xFFFF) if txid is None else txid
    header = struct.pack("!HHHHHH", txid, 0x0100 if not unicast_response else 0, 1, 0, 0, 0)
    qname = b"".join(bytes([len(p)]) + p.encode("ascii") for p in name.split(".") if p) + b"\x00"
    qclass = CLASS_IN | (0x8000 if unicast_response else 0)
    return txid, header + qname + struct.pack("!HH", qtype, qclass)


def _read_name(buf: bytes, off: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped, end, hops = False, off, 0
    while True:
        if off >= len(buf):
            raise DNSFormatError("name out of bounds")
        n = buf[off]
        if n & 0xC0 == 0xC0:
            if off + 1 >= len(buf):
                raise DNSFormatError("bad pointer")
            hops += 1
            if hops > 20:
                raise DNSFormatError("pointer loop")
            if not jumped:
                end = off + 2
            off = ((n & 0x3F) << 8) | buf[off + 1]
            jumped = True
            continue
        if n == 0:
            if not jumped:
                end = off + 1
            return ".".join(labels), end
        off += 1
        if off + n > len(buf):
            raise DNSFormatError("label out of bounds")
        labels.append(buf[off:off + n].decode("utf-8", "replace"))
        off += n


TXT = 16
SRV = 33


def _txt(rdata: bytes) -> dict[str, str]:
    """TXT strings ``key=value`` → dict (keys lowercased, first value wins)."""
    out: dict[str, str] = {}
    off = 0
    while off < len(rdata):
        n = rdata[off]
        item = rdata[off + 1:off + 1 + n].decode("utf-8", "replace")
        off += 1 + n
        key, _, value = item.partition("=")
        if key and key.lower() not in out:
            out[key.lower()] = value[:128]
    return out


def parse_records(buf: bytes, txid: int | None = None, *,
                  answers_only: bool = False) -> list[tuple[str, int, object]]:
    """All PTR/TXT/SRV records (answers and additionals) as ``(owner, type, value)``.

    PTR values are the target name, TXT values a dict, SRV values the target host.
    """
    if len(buf) < 12:
        raise DNSFormatError("short packet")
    rid, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", buf[:12])
    if not flags & 0x8000:
        raise DNSFormatError("not a response")
    if txid is not None and rid != txid and rid != 0:   # mDNS responders may answer with id 0
        raise DNSFormatError("transaction id mismatch")
    off = 12
    for _ in range(qd):
        _, off = _read_name(buf, off)
        off += 4
    out: list[tuple[str, int, object]] = []
    for _ in range(min(an if answers_only else an + ns + ar, 200)):
        owner, off = _read_name(buf, off)
        if off + 10 > len(buf):
            raise DNSFormatError("truncated record")
        rtype, _rclass, _ttl, rdlen = struct.unpack("!HHIH", buf[off:off + 10])
        off += 10
        if off + rdlen > len(buf):
            raise DNSFormatError("truncated rdata")
        if rtype == PTR:
            out.append((owner, PTR, _read_name(buf, off)[0]))
        elif rtype == TXT:
            out.append((owner, TXT, _txt(buf[off:off + rdlen])))
        elif rtype == SRV and rdlen > 6:
            out.append((owner, SRV, _read_name(buf, off + 6)[0]))
        off += rdlen
    return out


def parse_ptr_answers(buf: bytes, txid: int | None = None) -> list[str]:
    """Return the PTR targets in the answer section of a DNS response."""
    return [v for _o, t, v in parse_records(buf, txid, answers_only=True)  # type: ignore[misc]
            if t == PTR]
