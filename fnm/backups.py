"""State of the backups, for the web page and the alert when they stop.

Three sources, each written by the only process that knows it:

* ``meta.backup_status`` — ``fnmctl backup`` records every result there (the
  daily ``fnm-backup`` service runs it), including the error when one fails.
* The backup folder (``/var/backups/fnm``) — the archives that are actually kept.
* ``last-pull.json`` — written by the forced command of the read-only SSH key
  (``fnm-backup-pull``) each time another machine, normally a NAS, copies them.

``BackupWatch`` (a thread in fnm-web) checks once an hour and adds a
``backup_problem`` event when backups fail, stop, or stop being copied; one
event per problem, and again only after it was fixed and came back.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from .db import add_event, now

log = logging.getLogger("fnm.backups")

STATUS_KEY = "backup_status"
ALERT_KEY = "backup_alert"
GLOB = "fnm-backup-*.tar.gz"
STALE_AFTER = 36 * 3600          # the daily backup is late by half a day
COPY_STALE_AFTER = 48 * 3600     # the NAS copies nightly; two nights missed
CHECK_EVERY = 3600


def _meta(conn: sqlite3.Connection, key: str) -> dict:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    try:
        return json.loads(row["value"]) if row else {}
    except ValueError:
        return {}


def _set_meta(conn: sqlite3.Connection, key: str, value: dict) -> None:
    conn.execute("INSERT INTO meta(key, value) VALUES(?, ?)"
                 " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))


def record_ok(conn: sqlite3.Connection, path: Path, ts: int | None = None) -> None:
    state = _meta(conn, STATUS_KEY)
    state.update(ok_at=ts or now(), file=path.name, dir=str(path.parent), size=path.stat().st_size)
    _set_meta(conn, STATUS_KEY, state)


def record_error(conn: sqlite3.Connection, folder: Path, error: str, ts: int | None = None) -> None:
    state = _meta(conn, STATUS_KEY)
    state.update(error_at=ts or now(), error=error[:300], error_dir=str(folder))
    _set_meta(conn, STATUS_KEY, state)


def _archives(folder: Path) -> list[Path]:
    try:
        return sorted(folder.glob(GLOB), key=lambda f: f.name, reverse=True)
    except OSError:
        return []


def _pull(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("at"), int):
        return None
    src = data.get("from")
    return {"at": data["at"], "from": src if isinstance(src, str) and len(src) <= 64 else None}


def _is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:             # Python < 3.12 raises when a parent cannot be read
        return False


def status(conn: sqlite3.Connection, folder: Path, pull_file: Path, ts: int | None = None) -> dict[str, Any]:
    """Everything the page shows; ``state`` and ``copy_state`` drive its colour and the alert."""
    ts = ts or now()
    rec = _meta(conn, STATUS_KEY)
    scheduled = _is_dir(folder)
    kept = _archives(folder) if scheduled else []
    newest = None
    if kept:
        st = kept[0].stat()
        newest = {"name": kept[0].name, "at": int(st.st_mtime), "size": st.st_size}
    # With the daily backup, only what is in its folder counts: a manual backup
    # elsewhere (update.sh makes one) must not hide a timer that stopped working.
    if scheduled:
        last_ok = newest["at"] if newest else None
        mine = rec.get("error_dir") == str(folder)
    else:
        last_ok = rec.get("ok_at")
        mine = True
    error = ({"at": rec["error_at"], "error": rec.get("error", "")}
             if mine and rec.get("error_at") and rec["error_at"] > (last_ok or 0) else None)
    if error:
        state = "failed"
    elif not scheduled:
        state = "manual"            # Docker, or an install without the timer
    elif last_ok is None:
        state = "none"              # installed, but the first night has not come yet
    elif ts - last_ok > STALE_AFTER:
        state = "stale"
    else:
        state = "ok"

    pulled = _pull(pull_file)
    if not scheduled or pulled is None:
        copy_state = "none"         # nothing copies them (yet)
    elif ts - pulled["at"] > COPY_STALE_AFTER:
        copy_state = "stale"
    else:
        copy_state = "ok"
    return {
        "state": state, "scheduled": scheduled, "dir": str(folder), "count": len(kept),
        "newest": newest, "last_ok_at": last_ok, "error": error,
        "copy_state": copy_state, "copied": pulled,
        "stale_after_hours": STALE_AFTER // 3600, "copy_stale_after_hours": COPY_STALE_AFTER // 3600,
    }


def problem(st: dict) -> str | None:
    """The one problem worth an alert, if any: failed > stale > copy_stale."""
    if st["state"] in ("failed", "stale"):
        return st["state"]
    if st["copy_state"] == "stale":
        return "copy_stale"
    return None


def check(conn: sqlite3.Connection, folder: Path, pull_file: Path, ts: int | None = None) -> str | None:
    """Add a ``backup_problem`` event when a new problem appears. Returns it."""
    st = status(conn, folder, pull_file, ts)
    now_problem = problem(st)
    alerted = _meta(conn, ALERT_KEY).get("problem")
    if now_problem == alerted:
        return None
    _set_meta(conn, ALERT_KEY, {"problem": now_problem, "at": ts or now()})
    if now_problem is None:
        return None
    data = {"reason": now_problem, "last_ok_at": st["last_ok_at"],
            "copied_at": st["copied"]["at"] if st["copied"] else None}
    if st["error"]:
        data["error"] = st["error"]["error"]
    add_event(conn, "backup_problem", severity="warning", actor="system", data=data)
    return now_problem


class BackupWatch:
    """Hourly :func:`check` in a thread of fnm-web."""

    def __init__(self, conn_factory, folder: Path, pull_file: Path):
        self.conn_factory, self.folder, self.pull_file = conn_factory, folder, pull_file
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="fnm-backup-watch", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        self._stop.wait(120)        # let a just-restarted Pi run its catch-up backup first
        while not self._stop.is_set():
            try:
                check(self.conn_factory(), self.folder, self.pull_file)
            except Exception:       # never let a check kill the web service
                log.exception("backup check failed")
            self._stop.wait(CHECK_EVERY)
