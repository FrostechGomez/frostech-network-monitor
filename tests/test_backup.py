"""Scheduled backups: a folder of dated archives, the newest N kept, never half-written."""
import stat
import tarfile

from fnm import cli


def _names(folder):
    return sorted(p.name for p in folder.iterdir())


def test_backup_to_folder_is_group_readable_and_complete(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    folder = tmp_path / "bk"
    assert cli.main(["backup", "--dir", str(folder)]) == 0
    [archive] = list(folder.iterdir())
    assert archive.name.startswith("fnm-backup-") and archive.name.endswith(".tar.gz")
    assert stat.S_IMODE(archive.stat().st_mode) == 0o640
    with tarfile.open(archive) as tar:
        assert set(tar.getnames()) == {"fnm.db", "manifest.json"}


def test_backup_with_secrets_stays_private(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    cfg.secrets_path.write_text("{}")
    folder = tmp_path / "bk"
    assert cli.main(["backup", "--dir", str(folder), "--include-secrets"]) == 0
    [archive] = list(folder.iterdir())
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600


def test_explicit_output_stays_private(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    out = tmp_path / "one.tar.gz"
    assert cli.main(["backup", "-o", str(out)]) == 0
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert cli.main(["backup", "-o", str(out), "--dir", str(tmp_path)]) == 1


def test_keep_removes_only_the_oldest_archives(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    folder = tmp_path / "bk"
    folder.mkdir()
    for day in ("20261101", "20261102", "20261103"):
        (folder / f"fnm-backup-{day}-031500.tar.gz").write_bytes(b"old")
    (folder / "notes.txt").write_text("not a backup")
    assert cli.main(["backup", "--dir", str(folder), "--keep", "2"]) == 0
    names = _names(folder)
    assert "notes.txt" in names
    archives = [n for n in names if n.startswith("fnm-backup-")]
    assert len(archives) == 2
    assert "fnm-backup-20261103-031500.tar.gz" in archives        # newest old one kept
    assert not any(n.startswith("fnm-backup-202611") and n != "fnm-backup-20261103-031500.tar.gz" for n in archives)


def test_prune_never_deletes_everything(tmp_path):
    for day in ("20261101", "20261102"):
        (tmp_path / f"fnm-backup-{day}-000000.tar.gz").write_bytes(b"x")
    cli.prune_backups(tmp_path, 0)
    assert _names(tmp_path) == ["fnm-backup-20261102-000000.tar.gz"]


def test_failed_backup_leaves_no_partial_file(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    folder = tmp_path / "bk"

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(cli.os, "replace", boom)
    try:
        cli.main(["backup", "--dir", str(folder)])
    except OSError:
        pass
    assert _names(folder) == []
