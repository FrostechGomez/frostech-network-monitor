"""``fnmctl bench``: reproducible performance measurements.

Two modes (see docs/10-rendimiento.md):

* **synthetic** (default) — builds a throw-away database with N SYNTHETIC
  devices and D days of history, then times the presence engine and the main
  API endpoints. It needs no network and no running services, so the same
  command can be compared across Raspberry Pi 3B/4/5. Synthetic devices use
  locally administered MACs (02:fb:…) and 10.200.0.0/16; they never touch the
  real inventory.
* **live** (``--live``) — read-only snapshot of an installed FNM: real ARP
  scan durations from ``scan_runs``, CPU and memory of the systemd services
  over a short window, database size.

Results are printed as Markdown and can be saved as JSON (``--out``).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__

SERVICES = ("fnm-scanner", "fnm-web", "fnm-names", "fnm-dhcp")
DEFAULT_SIZES = (50, 250, 1000)


# --------------------------------------------------------------------------- host info
def _read(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip("\x00\n ")
    except OSError:
        return None


def host_info(data_dir: Path) -> dict[str, Any]:
    mem = None
    meminfo = _read("/proc/meminfo")
    if meminfo:
        for line in meminfo.splitlines():
            if line.startswith("MemTotal:"):
                mem = int(line.split()[1]) * 1024
    elif hasattr(os, "sysconf"):
        try:
            mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        except (ValueError, OSError):
            pass
    storage = None
    if shutil.which("findmnt"):
        try:
            storage = subprocess.run(["findmnt", "-no", "SOURCE,FSTYPE", "-T", str(data_dir)],
                                     capture_output=True, text=True, timeout=5).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            pass
    return {
        "thermal": thermal_info(),
        "model": _read("/proc/device-tree/model") or platform.machine(),
        "cpus": os.cpu_count(),
        "mem_total_bytes": mem,
        "os": _read("/etc/os-release") and next(
            (ln.split("=", 1)[1].strip('"') for ln in _read("/etc/os-release").splitlines()
             if ln.startswith("PRETTY_NAME=")), None) or platform.platform(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "fnm": __version__,
        "storage": storage,
    }


def thermal_info(sys_root: str = "/sys") -> dict[str, Any] | None:
    """Temperature and power state; throttling skews every number on a Pi.

    Read from sysfs, which works unprivileged (``fnmctl`` runs as ``fnm``,
    which cannot open /dev/vcio). ``vcgencmd get_throttled`` is added only
    when it actually works (e.g. run as root).
    """
    out: dict[str, Any] = {}
    temp = _read(f"{sys_root}/class/thermal/thermal_zone0/temp")
    if temp and temp.lstrip("-").isdigit():
        out["temp_c"] = round(int(temp) / 1000, 1)
    hwmon = Path(sys_root) / "class" / "hwmon"
    if hwmon.is_dir():
        for d in sorted(hwmon.iterdir()):
            if _read(str(d / "name")) == "rpi_volt":
                alarm = _read(str(d / "in0_lcrit_alarm"))
                if alarm in ("0", "1"):
                    out["undervoltage"] = alarm == "1"
    if shutil.which("vcgencmd"):
        try:
            r = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.startswith("throttled="):
                out["throttled"] = r.stdout.strip().split("=", 1)[1]
        except (OSError, subprocess.SubprocessError):
            pass
    return out or None


# --------------------------------------------------------------------------- helpers
def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(p / 100 * (len(s) - 1))))
    return round(s[k], 2)


def _maxrss_bytes() -> int:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r if sys.platform == "darwin" else r * 1024


def _cpu_seconds() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def _db_size(path: Path) -> int:
    return sum(p.stat().st_size for p in (path, Path(f"{path}-wal")) if p.exists())


def _roll(*parts: object) -> float:
    h = hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=4).digest()
    return int.from_bytes(h, "big") / 0xFFFFFFFF


# --------------------------------------------------------------------------- synthetic
def synthetic_hosts(n: int, scan_index: int, presence: float = 0.85):
    """SYNTHETIC scan result: N devices, ~``presence`` of them answering."""
    from .arpscan import Host
    hosts = []
    for i in range(n):
        if _roll(i, scan_index // 3) > presence:
            continue
        mac = "02:fb:%02x:%02x:%02x:%02x" % (i >> 24 & 255, i >> 16 & 255, i >> 8 & 255, i & 255)
        last = (i + (scan_index // 50 if i % 40 == 0 else 0)) % 65000 + 1   # a few DHCP moves
        hosts.append(Host(ip=f"10.200.{last // 256}.{last % 256}", mac=mac, vendor="[BENCH] Synthetic"))
    return hosts


def _fill_history(conn: sqlite3.Connection, n: int, days: int, interval: int, ts_end: int) -> None:
    """Bulk-insert D days of synthetic scan_runs/events at realistic rates.

    Replaying every scan would take hours on a Pi 3B; the database ends up
    the same shape: one scan_run per interval and ~4 presence events per
    device and day (plus an IP change every ~10 days).
    """
    start = ts_end - days * 86400
    conn.execute("BEGIN")
    conn.executemany(
        "INSERT INTO scan_runs(started_at, finished_at, status, trigger, iface, cidr, devices_found,"
        " new_devices, duration_ms) VALUES (?, ?, 'ok', 'schedule', 'bench0', '10.200.0.0/16', ?, 0, ?)",
        [(t, t + 3, int(n * 0.85), 3000) for t in range(start, ts_end, interval)],
    )
    ids = [r[0] for r in conn.execute("SELECT id FROM devices")]
    rows = []
    for dev in ids:
        for day in range(days):
            base = start + day * 86400
            for k in range(4):
                typ = "device_offline" if k % 2 == 0 else "device_returned"
                rows.append((base + k * 21600 + dev % 3600, typ, dev, '{"ip": "10.200.0.1"}'))
            if (dev + day) % 10 == 0:
                rows.append((base + 43200, "ip_changed", dev, '{"old_ip": "10.200.0.1", "new_ip": "10.200.0.2"}'))
    conn.executemany(
        "INSERT INTO events(ts, type, severity, device_id, actor, data, notified)"
        " VALUES (?, ?, 'info', ?, 'scanner', ?, 2)", rows)
    conn.execute("COMMIT")


def _asgi_get(app, path: str, cookie: str) -> int:
    """Run one GET through the full ASGI stack (middleware included), no HTTP client needed."""
    import asyncio

    raw_path, _, query = path.partition("?")
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
        "scheme": "http", "path": raw_path, "raw_path": raw_path.encode(), "root_path": "",
        "query_string": query.encode(), "server": ("127.0.0.1", 8080), "client": ("127.0.0.1", 50000),
        "headers": [(b"host", b"127.0.0.1"), (b"cookie", f"fnm_session={cookie}".encode())],
    }
    status = 0
    sent_body = False

    async def receive():
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.Event().wait()      # client never disconnects; cancelled when the response ends

    async def send(message):
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]

    asyncio.run(app(scope, receive, send))
    return status


def _api_timings(cfg, reps: int) -> dict[str, dict[str, float]]:
    from . import security
    from .db import connect
    from .web.app import create_app

    conn = connect(cfg.db_path)
    uid = conn.execute("INSERT INTO users(username, password_hash, created_at) VALUES"
                       " ('bench', 'x', 0)").lastrowid
    token, _csrf = security.create_session(conn, int(uid), 1, "127.0.0.1", "bench")
    paths = {
        "overview": "/api/overview",
        "devices": "/api/devices?limit=1000",
        "changes": "/api/changes",
        "activity_30d": "/api/stats/activity?range=30d",
        "export_csv": "/api/devices/export?format=csv",
    }
    app = create_app(cfg, start_background=False)
    out: dict[str, dict[str, float]] = {}
    for name, path in paths.items():
        _asgi_get(app, path, token)                # warm-up
        ms = []
        for _ in range(reps):
            t0 = time.perf_counter()
            code = _asgi_get(app, path, token)
            ms.append((time.perf_counter() - t0) * 1000)
            if code != 200:
                raise RuntimeError(f"{path}: HTTP {code}")
        out[name] = {"p50_ms": _pct(ms, 50), "p95_ms": _pct(ms, 95)}
    conn.close()
    return out


def run_synthetic(work_dir: Path, sizes: list[int], *, days: int = 30, interval: int = 300,
                  scans: int = 30, api_reps: int = 10, log=print) -> dict[str, Any]:
    from dataclasses import replace

    from . import engine
    from . import settings as settings_mod
    from .config import Config
    from .db import connect, init_db
    from .names import store

    results = []
    for n in sizes:
        run_dir = work_dir / f"n{n}"
        shutil.rmtree(run_dir, ignore_errors=True)
        run_dir.mkdir(parents=True)
        cfg = replace(Config(), data_dir=run_dir, simulation=True)
        conn = connect(cfg.db_path)
        init_db(conn)
        settings_mod.update(conn, {"scan_interval_seconds": max(60, interval)})
        ts = int(time.time()) - scans * interval
        log(f"  N={n}: building {days} days of synthetic history…")
        engine.apply_scan(conn, synthetic_hosts(n, 0, presence=1.0), ts=ts - days * 86400)  # baseline
        conn.execute("UPDATE devices SET first_seen=?, last_seen=?", (ts - days * 86400, ts))
        _fill_history(conn, n, days, interval, ts)
        conn.execute("BEGIN")
        for i, (dev,) in enumerate(conn.execute("SELECT id FROM devices").fetchall()):
            if i % 3 != 2:                                          # ~2/3 of devices get a name
                store.save(conn, dev, {"mdns": f"bench-{i}", "dns": f"bench-{i}"}, ts)
        conn.execute("COMMIT")

        log(f"  N={n}: timing {scans} scans…")
        cpu0, wall = _cpu_seconds(), []
        for k in range(1, scans + 1):
            hosts = synthetic_hosts(n, k)
            t0 = time.perf_counter()
            engine.apply_scan(conn, hosts, ts=ts + k * interval)
            wall.append((time.perf_counter() - t0) * 1000)
        cpu_per_scan = (_cpu_seconds() - cpu0) / scans * 1000

        log(f"  N={n}: timing API ({api_reps} requests per endpoint)…")
        conn.execute("UPDATE users SET visit_since=?", (ts,))
        api = _api_timings(cfg, api_reps)

        engine.prune(conn)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("devices", "events", "scan_runs", "ip_history", "device_names")}
        size = _db_size(cfg.db_path)
        conn.close()
        results.append({
            "devices": n,
            "apply_scan_ms": {"p50": _pct(wall, 50), "p95": _pct(wall, 95), "max": round(max(wall), 2)},
            "apply_scan_cpu_ms": round(cpu_per_scan, 2),
            "api_ms": api,
            "db_bytes": size,
            "db_bytes_per_device": round(size / n),
            "rows": counts,
        })
        shutil.rmtree(run_dir, ignore_errors=True)
    return {
        "mode": "synthetic",
        "params": {"days": days, "interval_seconds": interval, "scans": scans, "api_reps": api_reps},
        "peak_rss_bytes": _maxrss_bytes(),
        "results": results,
    }


# --------------------------------------------------------------------------- live
def _systemctl_show(unit: str) -> dict[str, str]:
    if not shutil.which("systemctl"):
        return {}
    try:
        out = subprocess.run(
            ["systemctl", "show", unit, "-p", "ActiveState", "-p", "CPUUsageNSec", "-p", "MainPID",
             "-p", "MemoryCurrent", "-p", "MemoryPeak", "-p", "ActiveEnterTimestampMonotonic"],
            capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def _proc_memory(pid: int | None, proc_root: str = "/proc") -> tuple[int | None, int | None]:
    """(RSS, peak RSS) of a process from /proc, in bytes.

    Fallback for systems where the cgroup memory controller is off
    (Raspberry Pi OS boots with ``cgroup_disable=memory``), so systemd
    reports MemoryCurrent/MemoryPeak as "[not set]".
    """
    if not pid:
        return None, None
    status = _read(f"{proc_root}/{pid}/status") or ""
    vals = {}
    for line in status.splitlines():
        key, _, rest = line.partition(":")
        if key in ("VmRSS", "VmHWM") and rest.split():
            vals[key] = int(rest.split()[0]) * 1024
    return vals.get("VmRSS"), vals.get("VmHWM")


def _int(v: str | None) -> int | None:
    try:
        n = int(v or "")
    except ValueError:
        return None
    return None if n >= 2 ** 63 else n          # systemd prints UINT64_MAX for "unknown"


def run_live(db_path: Path, window: int = 60, hours: int = 24, log=print) -> dict[str, Any]:
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=15)
    conn.row_factory = sqlite3.Row
    since = int(time.time()) - hours * 3600
    durs = [r[0] for r in conn.execute(
        "SELECT duration_ms FROM scan_runs WHERE status='ok' AND started_at>=? AND duration_ms IS NOT NULL",
        (since,))]
    failed = conn.execute("SELECT COUNT(*) FROM scan_runs WHERE status!='ok' AND status!='running'"
                          " AND started_at>=?", (since,)).fetchone()[0]
    found = [r[0] for r in conn.execute(
        "SELECT devices_found FROM scan_runs WHERE status='ok' AND started_at>=?", (since,))]
    devices = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    named = conn.execute("SELECT COUNT(*) FROM devices WHERE hostname IS NOT NULL").fetchone()[0]
    names_ms = conn.execute("SELECT last_run_ms FROM resolver_state WHERE id=1").fetchone()
    conn.close()

    before = {u: _systemctl_show(u) for u in SERVICES}
    services: dict[str, Any] = {}
    if any(before.values()):
        log(f"  sampling service CPU for {window} s…")
        time.sleep(window)
        for u in SERVICES:
            after = _systemctl_show(u)
            c0, c1 = _int(before[u].get("CPUUsageNSec")), _int(after.get("CPUUsageNSec"))
            cur, peak, source = _int(after.get("MemoryCurrent")), _int(after.get("MemoryPeak")), "cgroup"
            if cur is None:
                cur, peak = _proc_memory(_int(after.get("MainPID")))
                source = "proc" if cur is not None else None
            services[u] = {
                "active": after.get("ActiveState"),
                "cpu_percent": round((c1 - c0) / (window * 1e9) * 100, 2) if c0 is not None and c1 is not None else None,
                "memory_current_bytes": cur,
                "memory_peak_bytes": peak,
                "memory_source": source,     # cgroup = whole unit; proc = main process RSS / VmHWM
            }
    return {
        "mode": "live",
        "params": {"window_seconds": window, "hours": hours},
        "scan": {
            "ok": len(durs), "failed": failed,
            "duration_ms": {"p50": _pct(durs, 50), "p95": _pct(durs, 95),
                            "max": max(durs) if durs else None},
            "devices_found_avg": round(statistics.mean(found), 1) if found else None,
        },
        "devices": devices,
        "named_devices": named,
        "names_cycle_ms": names_ms[0] if names_ms else None,
        "db_bytes": _db_size(db_path),
        "services": services,
    }


# --------------------------------------------------------------------------- output
def _mb(b: int | None) -> str:
    return "—" if b is None else f"{b / 1048576:.1f} MB"


def to_markdown(report: dict[str, Any]) -> str:
    h = report["host"]
    lines = [f"**{h['model']}** · {h['cpus']} CPU · {_mb(h['mem_total_bytes'])} RAM · {h['os']} · "
             f"Python {h['python']} · SQLite {h['sqlite']} · FNM {h['fnm']}"
             + (f" · {h['storage']}" if h.get("storage") else "")
             + (" · " + ", ".join(f"{k}={v}" for k, v in h["thermal"].items()) if h.get("thermal") else ""), ""]
    if report["mode"] == "synthetic":
        p = report["params"]
        lines += [f"Synthetic: {p['days']} days of history, interval {p['interval_seconds']} s, "
                  f"{p['scans']} timed scans, peak RSS {_mb(report['peak_rss_bytes'])}.", "",
                  "| Devices | apply_scan p50 / p95 | CPU per scan | /overview p50 | /devices p50 | /changes p50 | DB size | per device |",
                  "|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for r in report["results"]:
            a, api = r["apply_scan_ms"], r["api_ms"]
            lines.append(f"| {r['devices']} | {a['p50']} / {a['p95']} ms | {r['apply_scan_cpu_ms']} ms | "
                         f"{api['overview']['p50_ms']} ms | {api['devices']['p50_ms']} ms | "
                         f"{api['changes']['p50_ms']} ms | {_mb(r['db_bytes'])} | {r['db_bytes_per_device'] / 1024:.1f} KB |")
    else:
        s = report["scan"]
        lines += ["| Metric | Value |", "|---|---:|",
                  f"| ARP scans (last {report['params']['hours']} h) | {s['ok']} ok · {s['failed']} failed |",
                  f"| Scan duration p50 / p95 / max | {s['duration_ms']['p50']} / {s['duration_ms']['p95']} / {s['duration_ms']['max']} ms |",
                  f"| Devices (inventory / avg. per scan) | {report['devices']} / {s['devices_found_avg']} |",
                  f"| Devices with host name | {report['named_devices']} |",
                  f"| Name lookup cycle | {report['names_cycle_ms']} ms |",
                  f"| Database size | {_mb(report['db_bytes'])} |"]
        for u, v in report["services"].items():
            lines.append(f"| {u}: CPU (avg. {report['params']['window_seconds']} s) / RAM now / RAM peak | "
                         f"{v['cpu_percent']} % / {_mb(v['memory_current_bytes'])} / {_mb(v['memory_peak_bytes'])} |")
    return "\n".join(lines)


def main(args, cfg) -> int:
    started = time.time()
    if args.live:
        if not cfg.db_path.exists():
            print(f"no database at {cfg.db_path}", file=sys.stderr)
            return 1
        print(f"FNM live benchmark ({cfg.db_path})")
        report = run_live(cfg.db_path, window=args.window, hours=args.hours)
    else:
        sizes = [int(x) for x in str(args.devices).split(",") if x.strip()]
        if not sizes or any(n < 1 or n > 4096 for n in sizes):
            print("--devices must be a comma-separated list between 1 and 4096", file=sys.stderr)
            return 2
        work = Path(args.dir) if args.dir else cfg.data_dir / "bench-tmp"
        print(f"FNM synthetic benchmark in {work} (removed afterwards)")
        try:
            report = run_synthetic(work, sizes, days=args.days, interval=args.interval,
                                   scans=args.scans, api_reps=args.api_reps)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    report["host"] = host_info(cfg.data_dir)
    report["started_at"] = int(started)
    report["elapsed_seconds"] = round(time.time() - started, 1)
    print()
    print(to_markdown(report))
    if args.out:
        out = Path(args.out)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        out.chmod(0o644)          # no secrets inside; must be copyable off the Pi without sudo
        print(f"\nsaved {args.out}")
    return 0
