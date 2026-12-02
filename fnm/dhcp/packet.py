"""Parse DHCP client messages out of raw Ethernet frames (pure, no I/O)."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from ..names.clean import clean_name

ETH_P_IP = 0x0800
ETH_P_8021Q = 0x8100
MAGIC = b"\x63\x82\x53\x63"
# DHCP message types sent by clients (53): DISCOVER, REQUEST, DECLINE, RELEASE, INFORM.
CLIENT_TYPES = {1: "discover", 3: "request", 4: "decline", 7: "release", 8: "inform"}


@dataclass(frozen=True)
class Observation:
    mac: str
    msg_type: str
    hostname: str | None = None
    vendor_class: str | None = None
    fingerprint: str | None = None       # option 55 as "1,3,6,15,…"
    requested_ip: str | None = None


def _text(raw: bytes, limit: int = 64) -> str | None:
    s = raw.decode("utf-8", errors="replace").replace("\x00", "").strip()
    s = "".join(ch for ch in s if ch.isprintable())
    return s[:limit] or None


def _fqdn(raw: bytes) -> str | None:
    # RFC 4702: flags, rcode1, rcode2, then the name (DNS wire format if E flag set).
    if len(raw) < 4:
        return None
    flags, name = raw[0], raw[3:]
    if flags & 0x04:
        labels, i = [], 0
        while i < len(name) and name[i] and len(labels) < 16:
            n = name[i]
            labels.append(name[i + 1:i + 1 + n].decode("ascii", errors="replace"))
            i += 1 + n
        text = ".".join(labels)
    else:
        text = name.decode("ascii", errors="replace")
    return clean_name(text.split(".")[0]) if text else None


def parse_options(buf: bytes) -> dict[int, bytes]:
    opts: dict[int, bytes] = {}
    i = 0
    while i < len(buf):
        code = buf[i]
        if code == 0:            # pad
            i += 1
            continue
        if code == 255 or i + 1 >= len(buf):
            break
        length = buf[i + 1]
        value = buf[i + 2:i + 2 + length]
        if len(value) < length:
            break
        opts[code] = opts.get(code, b"") + value     # RFC 3396 long options
        i += 2 + length
    return opts


def parse_bootp(payload: bytes) -> Observation | None:
    """Parse a BOOTP/DHCP message (UDP payload). Returns only client messages."""
    if len(payload) < 240 or payload[0] != 1 or payload[1] != 1 or payload[2] != 6:
        return None                       # op=BOOTREQUEST, htype=Ethernet, hlen=6
    if payload[236:240] != MAGIC:
        return None
    mac = ":".join(f"{b:02x}" for b in payload[28:34])
    opts = parse_options(payload[240:])
    mtype = CLIENT_TYPES.get(opts.get(53, b"\x00")[0] if opts.get(53) else 0)
    if mtype is None:
        return None
    hostname = clean_name(_text(opts[12])) if 12 in opts else None
    if not hostname and 81 in opts:
        hostname = _fqdn(opts[81])
    vendor = _text(opts[60], 120) if 60 in opts else None
    fp = ",".join(str(b) for b in opts[55][:64]) if 55 in opts else None
    req = opts.get(50)
    req_ip = ".".join(str(b) for b in req) if req and len(req) == 4 else None
    return Observation(mac=mac, msg_type=mtype, hostname=hostname, vendor_class=vendor,
                       fingerprint=fp, requested_ip=req_ip)


def parse_frame(frame: bytes) -> Observation | None:
    """Ethernet II (optionally one 802.1Q tag) → IPv4 → UDP 68→67 → DHCP."""
    if len(frame) < 14:
        return None
    off = 12
    (etype,) = struct.unpack_from("!H", frame, off)
    if etype == ETH_P_8021Q and len(frame) >= 18:
        off += 4
        (etype,) = struct.unpack_from("!H", frame, off)
    if etype != ETH_P_IP:
        return None
    ip = off + 2
    if len(frame) < ip + 20 or frame[ip] >> 4 != 4 or frame[ip + 9] != 17:
        return None
    if struct.unpack_from("!H", frame, ip + 6)[0] & 0x1FFF or frame[ip + 6] & 0x20:
        return None                       # fragments
    udp = ip + (frame[ip] & 0x0F) * 4
    if len(frame) < udp + 8:
        return None
    sport, dport, ulen = struct.unpack_from("!HHH", frame, udp)
    if dport != 67 or sport != 68:
        return None
    payload = frame[udp + 8:udp + max(ulen, 8)] if ulen >= 8 else frame[udp + 8:]
    return parse_bootp(payload)
