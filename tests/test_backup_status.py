"""What the page says about the backups, and the alert when they stop."""
import json
import os

import pytest

from fnm import backups, cli
from fnm.config import Config
from fnm.notify.dispatcher import should_notify
from fnm.notify.messages import render

H = 3600
NOW = 1_800_000_000


@pytest.fixture
def where(tmp_path):
    folder = tmp_path / "daily"
    folder.mkdir()
    return folder, tmp_path / "state" / "last-pull.json"


def _archive(folder, age_h, name=None):
    f = folder / (name or f"fnm-backup-{NOW - age_h * H}.tar.gz")
    f.write_bytes(b"x" * 10)
    os.utime(f, (NOW - age_h * H, NOW - age_h * H))
    return f


def _pulled(path, age_h, src="192.168.100.11"):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"at": NOW - age_h * H, "from": src}))


def _events(conn):
    return [dict(r) for r in conn.execute("SELECT type, data FROM events WHERE type='backup_problem'")]


def test_states(conn, where, tmp_path):
    folder, pull = where
    assert backups.status(conn, tmp_path / "missing", pull, NOW)["state"] == "manual"
    assert backups.status(conn, folder, pull, NOW)["state"] == "none"
    _archive(folder, 40)
    assert backups.status(conn, folder, pull, NOW)["state"] == "stale"
    _archive(folder, 2)
    st = backups.status(conn, folder, pull, NOW)
    assert st["state"] == "ok" and st["count"] == 2 and st["last_ok_at"] == NOW - 2 * H
    assert st["copy_state"] == "none"
    backups.record_error(conn, folder, "OSError: disk full", NOW - H)
    st = backups.status(conn, folder, pull, NOW)
    assert st["state"] == "failed" and "disk full" in st["error"]["error"]


def test_a_manual_backup_elsewhere_does_not_hide_a_stopped_timer(conn, where, tmp_path):
    folder, pull = where
    _archive(folder, 50)
    other = tmp_path / "manual" / "fnm-backup-x.tar.gz"
    other.parent.mkdir()
    other.write_bytes(b"x")
    backups.record_ok(conn, other, NOW - H)
    backups.record_error(conn, other.parent, "boom", NOW)          # not the daily folder
    assert backups.status(conn, folder, pull, NOW)["state"] == "stale"


def test_copy_state(conn, where):
    folder, pull = where
    _archive(folder, 2)
    _pulled(pull, 3)
    st = backups.status(conn, folder, pull, NOW)
    assert st["copy_state"] == "ok" and st["copied"] == {"at": NOW - 3 * H, "from": "192.168.100.11"}
    _pulled(pull, 50)
    assert backups.status(conn, folder, pull, NOW)["copy_state"] == "stale"
    pull.write_text("not json")
    assert backups.status(conn, folder, pull, NOW)["copy_state"] == "none"
    pull.write_text(json.dumps({"at": "yesterday"}))
    assert backups.status(conn, folder, pull, NOW)["copied"] is None


def test_alerts_once_per_problem_and_again_after_it_is_fixed(conn, where):
    folder, pull = where
    _archive(folder, 40)
    assert backups.check(conn, folder, pull, NOW) == "stale"
    assert backups.check(conn, folder, pull, NOW + H) is None              # same problem: no repeat
    assert len(_events(conn)) == 1
    _archive(folder, 0)
    _pulled(pull, 1)
    assert backups.check(conn, folder, pull, NOW) is None                  # fixed
    _pulled(pull, 60)
    assert backups.check(conn, folder, pull, NOW) == "copy_stale"
    [_, ev] = _events(conn)
    assert json.loads(ev["data"])["reason"] == "copy_stale"


def test_nothing_to_alert_without_the_timer(conn, tmp_path):
    assert backups.check(conn, tmp_path / "missing", tmp_path / "p.json", NOW) is None
    assert _events(conn) == []


def test_fnmctl_records_success_and_failure(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    folder = tmp_path / "daily"
    assert cli.main(["backup", "--dir", str(folder)]) == 0
    rec = backups._meta(conn, backups.STATUS_KEY)
    assert rec["dir"] == str(folder) and rec["file"].startswith("fnm-backup-")

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(cli, "_write_backup", boom)
    assert cli.main(["backup", "--dir", str(folder)]) == 1
    rec = backups._meta(conn, backups.STATUS_KEY)
    assert rec["error"] == "OSError: disk full" and rec["error_dir"] == str(folder)


def test_backup_alert_is_always_sent_and_reads_well(conn):
    cfg = {"notify_events": [], "notify_offline_for": "none"}
    ev = {"type": "backup_problem", "data": {"reason": "stale", "last_ok_at": NOW - 40 * H}}
    assert should_notify(ev, None, cfg)
    title, rows = render(ev, None, "es")
    assert "respaldos" in title and "No se ha hecho ningún respaldo desde" in rows[0][1]
    title, rows = render({"type": "backup_problem", "data": {"reason": "failed", "error": "x"}}, None, "en")
    assert rows[0][1] == "The last backup failed." and rows[1] == ("Error", "x")
    _, rows = render({"type": "backup_problem", "data": {"reason": "stale", "last_ok_at": None}}, None, "es")
    assert rows[0][1] == "Todavía no se ha hecho ningún respaldo."


def test_config_reads_backup_paths(tmp_path):
    p = tmp_path / "fnm.toml"
    p.write_text('[backup]\ndir = "/srv/b"\npull_file = "/srv/p.json"\n')
    from fnm.config import load_config
    c = load_config(p)
    assert str(c.backup_dir) == "/srv/b" and str(c.backup_pull_file) == "/srv/p.json"
    assert str(Config().backup_dir) == "/var/backups/fnm"
