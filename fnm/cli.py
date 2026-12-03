"""``fnmctl`` — administration helper for Frostech Network Monitor."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from . import __version__, backups, security
from .config import load_config
from .db import add_event, connect, init_db, now


def cmd_init(args, cfg) -> int:
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    if not recover_database(cfg):
        return 1
    conn = connect(cfg.db_path)
    init_db(conn)
    print(f"database ready: {cfg.db_path}")
    return 0


def cmd_setup_code(args, cfg) -> int:
    conn = connect(cfg.db_path)
    init_db(conn)
    if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        print("Setup already completed; no setup code needed.")
        return 0
    path = cfg.setup_code_path
    if args.regenerate or not path.exists():
        import secrets as _s
        path.write_text(_s.token_hex(4).upper() + "\n")
        path.chmod(0o600)
    print(path.read_text().strip())
    return 0


def cmd_reset_password(args, cfg) -> int:
    conn = connect(cfg.db_path)
    init_db(conn)
    row = conn.execute("SELECT id FROM users WHERE username=?", (args.username,)).fetchone()
    if row is None:
        print(f"user not found: {args.username}", file=sys.stderr)
        return 1
    pw = getpass.getpass("New password: ")
    if pw != getpass.getpass("Repeat: "):
        print("passwords do not match", file=sys.stderr)
        return 1
    problems = security.password_problems(pw, args.username)
    if problems:
        print("weak password: " + ", ".join(problems), file=sys.stderr)
        return 1
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (security.hash_password(pw), row["id"]))
    conn.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
    conn.execute("DELETE FROM login_attempts")
    add_event(conn, "password_reset_cli", actor="cli", data={"username": args.username}, notified=2)
    print("password updated; all sessions closed")
    return 0


BACKUP_GLOB = "fnm-backup-*.tar.gz"


def prune_backups(folder: Path, keep: int) -> list[Path]:
    """Delete all but the ``keep`` newest ``fnm-backup-*.tar.gz`` in ``folder``."""
    olds = sorted(folder.glob(BACKUP_GLOB), key=lambda f: f.name, reverse=True)[max(keep, 1):]
    for f in olds:
        f.unlink(missing_ok=True)
    return olds


def cmd_backup(args, cfg) -> int:
    if args.output and args.dir:
        print("use either --output or --dir", file=sys.stderr)
        return 1
    if args.output:
        out = Path(args.output).resolve()
    else:
        folder = Path(args.dir).resolve() if args.dir else cfg.data_dir / "backups"
        folder.mkdir(exist_ok=True)
        out = folder / f"fnm-backup-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    try:
        _write_backup(args, cfg, out)
    except Exception as exc:
        # Recorded so the web page and the hourly check can say it failed.
        try:
            backups.record_error(connect(cfg.db_path), out.parent, f"{type(exc).__name__}: {exc}")
        except Exception:
            pass
        print(f"backup failed: {exc}", file=sys.stderr)
        return 1
    print(f"backup written: {out}")
    if not args.output:
        backups.record_ok(connect(cfg.db_path), out)
    if args.keep:
        for f in prune_backups(out.parent, args.keep):
            print(f"removed old backup: {f.name}")
    if not args.include_secrets:
        print("note: secrets (Telegram token, SMTP password) were NOT included; use --include-secrets")
    return 0


def _write_backup(args, cfg, out: Path) -> None:
    # Written under a hidden name and renamed when complete, so whatever copies
    # the folder (a NAS pulling it, say) never takes a half-written archive.
    part = out.with_name(f".{out.name}.part")
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "fnm.db"
        src = connect(cfg.db_path)
        dst = sqlite3.connect(snap)
        src.backup(dst)  # consistent online snapshot
        src.close()
        dst.close()
        manifest = Path(tmp) / "manifest.json"
        manifest.write_text(json.dumps({"version": __version__, "created_at": now(),
                                        "includes_secrets": bool(args.include_secrets)}))
        try:
            with tarfile.open(part, "w:gz") as tar:
                tar.add(snap, "fnm.db")
                tar.add(manifest, "manifest.json")
                if args.include_secrets and cfg.secrets_path.exists():
                    tar.add(cfg.secrets_path, "secrets.json")
            # In a backup folder, group-readable unless it holds the secrets: the
            # folder's group decides who else may read it (fnm-backup, for the
            # scheduled copy a NAS pulls).
            os.chmod(part, 0o600 if args.include_secrets or args.output else 0o640)
            os.replace(part, out)
        finally:
            part.unlink(missing_ok=True)


class BadBackup(Exception):
    pass


def unpack_backup(archive: Path, dest: str) -> set[str]:
    """Extract a backup into ``dest`` and return its file names, or raise
    BadBackup if it is not an FNM backup or its database is damaged."""
    try:
        with tarfile.open(archive, "r:gz") as tar:
            names = set(tar.getnames())
            if not {"fnm.db", "manifest.json"} <= names or names - {"fnm.db", "manifest.json", "secrets.json"}:
                raise BadBackup("not a valid FNM backup")
            for member in tar.getmembers():
                if not member.isfile():
                    raise BadBackup("not a valid FNM backup")
                tar.extract(member, dest)
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise BadBackup(f"not a valid FNM backup ({exc})") from exc
    if database_problem(Path(dest) / "fnm.db", full=True):
        raise BadBackup("backup database is corrupted")
    return names


def database_problem(path: Path, full: bool = False) -> str | None:
    """Why the SQLite file at ``path`` is damaged, or None when it is fine or
    does not exist yet. A database that is merely busy or unreadable raises
    instead: that is not damage, and nothing should be replaced for it."""
    if not path.exists():
        return None
    try:
        conn = sqlite3.connect(str(path), timeout=15)
        try:
            result = conn.execute("PRAGMA integrity_check" if full else "PRAGMA quick_check").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.OperationalError:
        raise
    except sqlite3.DatabaseError as exc:
        return str(exc)
    return None if result == "ok" else str(result)


def backup_candidates(cfg) -> list[Path]:
    """Every backup archive FNM keeps, newest first: the one fnm-update makes
    before installing and the daily ones."""
    found: set[Path] = set()
    for folder in (cfg.data_dir / "backups", cfg.backup_dir):
        try:
            found.update(p for p in folder.glob("fnm-backup-*.tar.gz") if p.is_file())
        except OSError:
            pass
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def recover_database(cfg) -> bool:
    """If FNM's database is damaged, keep it aside and put the newest healthy
    backup in its place. Returns False only when it is damaged and no backup
    can replace it. Run with the FNM services stopped (installers do)."""
    problem = database_problem(cfg.db_path)
    if problem is None:
        return True
    print(f"FNM's database is damaged: {problem}", file=sys.stderr)
    for archive in backup_candidates(cfg):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                unpack_backup(archive, tmp)
            except BadBackup as exc:
                print(f"  skipping {archive}: {exc}", file=sys.stderr)
                continue
            kept = cfg.db_path.with_name(f"{cfg.db_path.name}.damaged-{time.strftime('%Y%m%d-%H%M%S')}")
            for suffix in ("", "-wal", "-shm"):
                part = Path(str(cfg.db_path) + suffix)
                if part.exists():
                    part.rename(str(kept) + suffix)
            shutil.copyfile(Path(tmp) / "fnm.db", cfg.db_path)
        made = int(archive.stat().st_mtime)
        conn = connect(cfg.db_path)
        init_db(conn)
        add_event(conn, "database_recovered", severity="warning", actor="system",
                  data={"backup": str(archive), "backup_at": made, "damaged_copy": str(kept)})
        conn.close()
        print(f"Recovered it from the backup of {time.strftime('%Y-%m-%d %H:%M', time.localtime(made))} ({archive}).\n"
              f"Anything recorded after that backup is not in it. The damaged file is kept as {kept}.",
              file=sys.stderr)
        return True
    print("There is no healthy backup to recover it from. If you have one elsewhere: sudo fnmctl restore FILE",
          file=sys.stderr)
    return False


def cmd_restore(args, cfg) -> int:
    src = Path(args.archive)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            names = unpack_backup(src, tmp)
        except BadBackup as exc:
            print(exc, file=sys.stderr)
            return 1
        # The fnmctl wrapper stops the services itself and says so (FNM_SERVICES_STOPPED).
        managed = os.environ.get("FNM_SERVICES_STOPPED") == "1"
        if not args.yes:
            what = "your inventory, account and settings" + (" and secrets" if "secrets.json" in names else "")
            hint = "" if managed else " Stop the FNM services first."
            ans = input(f"This will REPLACE {what} with the backup.{hint} Continue? [y/N] ")
            if ans.strip().lower() not in ("y", "yes", "s", "si", "sí"):
                return 1
        for suffix in ("-wal", "-shm"):
            Path(str(cfg.db_path) + suffix).unlink(missing_ok=True)
        shutil.copyfile(Path(tmp) / "fnm.db", cfg.db_path)
        if "secrets.json" in names:
            shutil.copyfile(Path(tmp) / "secrets.json", cfg.secrets_path)
            os.chmod(cfg.secrets_path, 0o600)
    print("restore complete" if os.environ.get("FNM_SERVICES_STOPPED") == "1"
          else "restore complete; start the FNM services again")
    return 0


def cmd_scan_once(args, cfg) -> int:
    from .scanner import Scanner
    conn = connect(cfg.db_path)
    init_db(conn)
    print(json.dumps(Scanner(cfg, conn).run_once("manual")))
    return 0


def seed_simulated_history(conn, days: int, step: int = 1800) -> None:
    """Backfill FICTITIOUS scans so charts have data in simulation mode."""
    from . import engine, simulator
    start = now() - days * 86400
    for i, ts in enumerate(range(start, now() - step, step)):
        result = simulator.scan(i)
        stats = engine.apply_scan(conn, result.hosts, ts=ts)
        conn.execute(
            "INSERT INTO scan_runs(started_at, finished_at, status, trigger, iface, cidr, devices_found,"
            " new_devices, duration_ms) VALUES (?, ?, 'ok', 'schedule', ?, ?, ?, ?, ?)",
            (ts, ts + 2, simulator.SIM_IFACE, simulator.SIM_CIDR, stats.found, stats.new, 1800),
        )
    conn.execute("UPDATE events SET notified=2 WHERE notified=0")
    print(f"seeded {days} days of SIMULATED history")


def cmd_dev(args, cfg) -> int:
    """Run web + scanner in one process for local development (simulation forced)."""
    import threading
    import uvicorn
    from dataclasses import replace
    from .scanner import Scanner
    from .web.app import create_app

    cfg = replace(cfg, simulation=True, port=args.port, host="127.0.0.1")
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    conn = connect(cfg.db_path)
    init_db(conn)
    from . import settings as settings_mod
    settings_mod.update(conn, {"scan_interval_seconds": max(60, args.interval)})
    if args.history_days and not conn.execute("SELECT 1 FROM scan_runs LIMIT 1").fetchone():
        seed_simulated_history(conn, args.history_days)
    scanner = Scanner(cfg, conn)
    threading.Thread(target=scanner.loop, daemon=True).start()
    from .names.resolver import Resolver
    resolver = Resolver(cfg, connect(cfg.db_path))
    threading.Thread(target=resolver.loop, daemon=True).start()
    print("SIMULATION MODE — all devices are fictitious")
    uvicorn.run(create_app(cfg), host=cfg.host, port=cfg.port, log_level="warning")
    scanner.stop = resolver.stop = True
    return 0


def cmd_bench(args, cfg) -> int:
    from . import bench
    return bench.main(args, cfg)


def cmd_oui(args, cfg) -> int:
    from . import oui
    if args.action == "update":
        print("downloading the IEEE registries (MA-L, MA-M, MA-S, IAB)…", flush=True)
        try:
            entries = oui.fetch_ieee()
        except (OSError, oui.OuiError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        path = Path(cfg.data_dir) / oui.FILENAME
        try:
            gid = path.parent.stat().st_gid
        except OSError:
            gid = None
        oui.write_atomic(path, oui.build(entries), gid=gid if os.geteuid() == 0 else None)
        print(f"saved {len(entries)} prefixes to {path}; the scanner uses it from the next scan")
        return 0
    if args.action == "lookup":
        for mac in args.macs:
            print(f"{mac}\t{oui.lookup(mac, cfg.data_dir) or '-'}")
        return 0
    db = oui.database(cfg.data_dir)
    if db is None:
        print("no vendor database found", file=sys.stderr)
        return 1
    where = "downloaded" if db.path != oui.BUNDLED else "bundled"
    print(f"{db.info} · {len(db)} prefixes · {where} · {db.path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fnmctl", description="Frostech Network Monitor admin tool")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create or migrate the database")
    sc = sub.add_parser("setup-code", help="show the one-time setup code")
    sc.add_argument("--regenerate", action="store_true")
    rp = sub.add_parser("reset-password", help="reset an administrator password")
    rp.add_argument("username")
    bk = sub.add_parser("backup", help="create a backup archive")
    bk.add_argument("-o", "--output")
    bk.add_argument("--dir", help="folder for a dated archive (default: <data>/backups)")
    bk.add_argument("--keep", type=int, default=0, metavar="N",
                    help="then keep only the N newest archives in that folder")
    bk.add_argument("--include-secrets", action="store_true")
    rs = sub.add_parser("restore", help="restore a backup archive")
    rs.add_argument("archive")
    rs.add_argument("-y", "--yes", action="store_true")
    sub.add_parser("scan-once", help="run a single scan now")
    dv = sub.add_parser("dev", help="development server with simulated network")
    dv.add_argument("--port", type=int, default=6767)
    dv.add_argument("--interval", type=int, default=60)
    dv.add_argument("--history-days", type=int, default=0,
                    help="backfill N days of simulated scans (empty database only)")
    bn = sub.add_parser("bench", help="measure performance (synthetic by default, --live on a running install)")
    bn.add_argument("--live", action="store_true", help="read-only snapshot of this installation")
    bn.add_argument("--devices", default="50,250,1000", help="synthetic: comma-separated device counts")
    bn.add_argument("--days", type=int, default=30, help="synthetic: days of history")
    bn.add_argument("--interval", type=int, default=300, help="synthetic: scan interval in seconds")
    bn.add_argument("--scans", type=int, default=30, help="synthetic: timed scans per size")
    bn.add_argument("--api-reps", type=int, default=10, help="synthetic: requests per API endpoint")
    bn.add_argument("--dir", help="synthetic: work directory (default: <data_dir>/bench-tmp)")
    bn.add_argument("--window", type=int, default=60, help="live: seconds to sample service CPU")
    bn.add_argument("--hours", type=int, default=24, help="live: scan history to summarise")
    bn.add_argument("-o", "--out", help="also write the full report as JSON")
    ou = sub.add_parser("oui", help="MAC vendor database: status, update from the IEEE, lookup")
    ou.add_argument("action", nargs="?", choices=("status", "update", "lookup"), default="status")
    ou.add_argument("macs", nargs="*", help="lookup: MAC addresses")
    args = p.parse_args(argv)
    os.umask(0o007)  # DB files must stay group-writable for both services
    cfg = load_config()
    handler = {"init": cmd_init, "setup-code": cmd_setup_code, "reset-password": cmd_reset_password,
               "backup": cmd_backup, "restore": cmd_restore, "scan-once": cmd_scan_once, "bench": cmd_bench,
               "dev": cmd_dev, "oui": cmd_oui}[args.cmd]
    return handler(args, cfg)


if __name__ == "__main__":
    sys.exit(main())
