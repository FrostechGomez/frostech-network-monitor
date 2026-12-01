from dataclasses import replace

from fnm import cli
from fnm.scanner import Scanner


def test_simulated_scan_and_failures(cfg, conn):
    sc = Scanner(cfg, conn)
    r = sc.run_once()
    assert r["status"] == "ok" and r["found"] > 0
    assert conn.execute("SELECT simulation FROM scanner_state").fetchone() is not None
    # real mode with a missing binary -> recorded error, only first one notifiable
    real = Scanner(replace(cfg, simulation=False, arp_scan_path="/nonexistent/arp-scan"), conn)
    from fnm import settings
    settings.update(conn, {"interface": "eth0", "cidr": "192.168.77.0/24"})
    assert real.run_once()["status"] == "error"
    assert real.run_once()["status"] == "error"
    errs = conn.execute("SELECT notified FROM events WHERE type='scan_error' ORDER BY id").fetchall()
    assert [e[0] for e in errs] == [0, 2]
    # devices must not go offline because of failed scans
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE presence='offline'").fetchone()[0] == 0
    assert sc.run_once()["status"] == "ok"
    assert conn.execute("SELECT COUNT(*) FROM events WHERE type='scan_recovered'").fetchone()[0] == 1


def test_manual_request_is_consumed(cfg, conn):
    sc = Scanner(cfg, conn)
    conn.execute("INSERT INTO scan_requests(requested_at, requested_by) VALUES (1, 'x')")
    assert sc._pending_request() is True
    assert sc._pending_request() is False


def test_backup_restore_roundtrip(cfg, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    Scanner(cfg, conn).run_once()
    n = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    out = tmp_path / "b.tar.gz"
    assert cli.main(["backup", "-o", str(out)]) == 0
    conn.execute("DELETE FROM devices")
    conn.close()
    assert cli.main(["restore", str(out), "-y"]) == 0
    from fnm.db import connect
    assert connect(cfg.db_path).execute("SELECT COUNT(*) FROM devices").fetchone()[0] == n
