"""Run arp-scan and parse its ``--plain`` output."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

from . import oui
from .netutil import is_valid_cidr, is_valid_iface, is_valid_ipv4, normalize_mac

_DUP_RE = re.compile(r"\s*\(DUP:\s*\d+\)\s*$")


@dataclass(frozen=True)
class Host:
    ip: str
    mac: str
    vendor: str | None


@dataclass
class ScanResult:
    hosts: list[Host]
    duplicates: list[Host]   # extra replies: same IP from another MAC, or repeated replies
    raw_lines: int


class ScanError(RuntimeError):
    pass


class ScanTimeout(ScanError):
    pass


def build_command(arp_scan: str, iface: str, cidr: str, retry: int, timeout_ms: int) -> list[str]:
    if not is_valid_iface(iface):
        raise ScanError("invalid interface name")
    if not is_valid_cidr(cidr):
        raise ScanError("invalid network")
    return [
        arp_scan,
        f"--interface={iface}",
        "--plain",
        f"--retry={int(retry)}",
        f"--timeout={int(timeout_ms)}",
        "--",
        cidr,
    ]


def _clean_vendor(v: str) -> str | None:
    v = _DUP_RE.sub("", v).strip()
    if not v or v.lower().startswith("(unknown"):
        return None
    return v[:120]


def parse_output(text: str) -> ScanResult:
    hosts: dict[str, Host] = {}
    dups: list[Host] = []
    seen_ips: dict[str, str] = {}
    count = 0
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        ip, mac = parts[0].strip(), normalize_mac(parts[1])
        if not mac or not is_valid_ipv4(ip):
            continue
        count += 1
        host = Host(ip=ip, mac=mac, vendor=_clean_vendor(parts[2]) if len(parts) > 2 else None)
        if mac in hosts or (ip in seen_ips and seen_ips[ip] != mac):
            dups.append(host)
            if mac in hosts:
                continue
        hosts[mac] = host
        seen_ips.setdefault(ip, mac)
    return ScanResult(hosts=list(hosts.values()), duplicates=dups, raw_lines=count)


def run(arp_scan: str, iface: str, cidr: str, *, retry: int, timeout_ms: int,
        overall_timeout: int) -> ScanResult:
    cmd = build_command(arp_scan, iface, cidr, retry, timeout_ms)
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=overall_timeout,
            check=False, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as exc:
        raise ScanTimeout(f"arp-scan exceeded {overall_timeout}s") from exc
    except FileNotFoundError as exc:
        raise ScanError("arp-scan is not installed") from exc
    except OSError as exc:
        raise ScanError(f"cannot execute arp-scan: {exc.strerror}") from exc
    if proc.returncode != 0:
        msg = (proc.stderr or "").strip().splitlines()
        detail = msg[-1][:200] if msg else f"exit code {proc.returncode}"
        if "permission" in detail.lower() or "operation not permitted" in detail.lower():
            detail += " (missing CAP_NET_RAW?)"
        raise ScanError(detail)
    return parse_output(proc.stdout)


def with_vendors(result: ScanResult, data_dir: Path | None = None) -> ScanResult:
    """Prefer FNM's IEEE database over arp-scan's own file, which is often years old."""
    db = oui.database(data_dir)
    if db is None:
        return result

    def fix(h: Host) -> Host:
        v = db.lookup(h.mac)
        return replace(h, vendor=v) if v and v != h.vendor else h

    return ScanResult(hosts=[fix(h) for h in result.hosts],
                      duplicates=[fix(h) for h in result.duplicates], raw_lines=result.raw_lines)
