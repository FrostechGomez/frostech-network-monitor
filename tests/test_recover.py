"""A damaged database is replaced with the newest healthy backup when FNM is
installed or updated (``fnmctl init``), instead of stopping the update."""
import os
import sqlite3

from fnm import cli
from fnm.db import add_event, connect
from fnm.notify.dispatcher import should_notify
from fnm.notify.messages import render


def _fill(conn, n=400):
    for i in range(n):
        add_event(conn, "scan_error", data={"error": "x" * 200, "i": i})


def _damage(path):
    """Cut the file short, as when a checkpoint is lost: the header still
    promises pages that are no longer there."""
    size = path.stat().st_size
    with open(path, "r+b") as f:
        f.truncate(size // 3)


def _events(path, type_):
    c = sqlite3.connect(path)
    try:
        return c.execute("SELECT data FROM events WHERE type=?", (type_,)).fetchall()
    finally:
        c.close()


def _backup(cfg, monkeypatch, when):
    """Make a backup in the folder fnm-update uses, dated ``when``."""
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    assert cli.main(["backup"]) == 0
    [newest] = sorted((cfg.data_dir / "backups").glob("fnm-backup-*.tar.gz"), key=os.path.getmtime)[-1:]
    os.utime(newest, (when, when))
    return newest


def test_healthy_database_is_left_alone(cfg, conn, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    _fill(conn, 5)
    conn.close()
    assert cli.main(["init"]) == 0
    assert not list(cfg.data_dir.glob("fnm.db.damaged-*"))
    assert _events(cfg.db_path, "database_recovered") == []


def test_damaged_database_comes_back_from_the_newest_backup(cfg, conn, monkeypatch, capsys):
    _fill(conn)
    add_event(conn, "login", data={"marker": "before-backup"})
    _backup(cfg, monkeypatch, 1_700_000_000)
    conn.close()
    _damage(cfg.db_path)
    assert cli.database_problem(cfg.db_path)

    assert cli.main(["init"]) == 0

    assert cli.database_problem(cfg.db_path, full=True) is None
    assert any("before-backup" in d for (d,) in _events(cfg.db_path, "login"))
    [(data,)] = _events(cfg.db_path, "database_recovered")
    assert "fnm-backup-" in data
    [kept] = [p for p in cfg.data_dir.glob("fnm.db.damaged-*") if not p.name.endswith(("-wal", "-shm"))]
    assert cli.database_problem(kept)                      # the damaged file is kept, untouched
    err = capsys.readouterr().err
    assert "damaged" in err and "Recovered it from the backup" in err


def test_a_damaged_backup_is_skipped_for_an_older_good_one(cfg, conn, monkeypatch, capsys):
    _fill(conn)
    good = _backup(cfg, monkeypatch, 1_700_000_000)
    bad = cfg.data_dir / "backups" / "fnm-backup-20991231-000000.tar.gz"
    bad.write_bytes(b"not a tarball")
    os.utime(bad, (1_800_000_000, 1_800_000_000))
    conn.close()
    _damage(cfg.db_path)

    assert cli.main(["init"]) == 0
    [(data,)] = _events(cfg.db_path, "database_recovered")
    assert good.name in data
    assert f"skipping {bad}" in capsys.readouterr().err


def test_daily_backups_are_used_too(cfg, conn, monkeypatch):
    _fill(conn)
    daily = cfg.backup_dir
    daily.mkdir()
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    assert cli.main(["backup", "--dir", str(daily)]) == 0
    conn.close()
    _damage(cfg.db_path)
    assert cli.main(["init"]) == 0
    [(data,)] = _events(cfg.db_path, "database_recovered")
    assert str(daily) in data


def test_without_a_backup_nothing_is_replaced(cfg, conn, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    _fill(conn)
    conn.close()
    _damage(cfg.db_path)
    before = cfg.db_path.read_bytes()

    assert cli.main(["init"]) == 1
    assert cfg.db_path.read_bytes() == before
    assert not list(cfg.data_dir.glob("fnm.db.damaged-*"))
    assert "no healthy backup" in capsys.readouterr().err


def test_a_busy_or_unreadable_database_is_not_called_damaged(cfg, conn, monkeypatch):
    def locked(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(cli.sqlite3, "connect", locked)
    try:
        cli.database_problem(cfg.db_path)
    except sqlite3.OperationalError:
        pass                                               # raised, so nothing gets replaced
    else:
        raise AssertionError("a locked database must not be treated as damaged")


def test_restore_of_a_missing_file_says_so(cfg, conn, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    assert cli.main(["restore", str(cfg.data_dir / "nope.tar.gz"), "--yes"]) == 1
    assert "not a valid FNM backup" in capsys.readouterr().err


def test_recovery_is_always_notified():
    event = {"type": "database_recovered", "data": {"backup_at": 1_700_000_000}}
    assert should_notify(event, None, {"notify_events": []})
    title, rows = render(event, None, "es")
    assert "recuperados" in title
    assert any("respaldo de" in value for _, value in rows)
