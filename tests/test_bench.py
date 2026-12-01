import json

from fnm import bench, cli
from fnm.scanner import Scanner


def test_synthetic_bench_small(tmp_path):
    report = bench.run_synthetic(tmp_path / "work", [20], days=2, interval=600, scans=3,
                                 api_reps=2, log=lambda *_: None)
    r = report["results"][0]
    assert r["devices"] == 20 and r["rows"]["devices"] == 20
    assert r["rows"]["events"] > 20 * 4 and r["rows"]["device_names"] > 0
    assert set(r["api_ms"]) == {"overview", "devices", "changes", "activity_30d", "export_csv"}
    assert r["db_bytes"] > 0 and r["apply_scan_ms"]["p50"] >= 0
    assert not (tmp_path / "work" / "n20").exists()          # cleaned up
    report["host"] = bench.host_info(tmp_path)
    assert "| 20 |" in bench.to_markdown(report)


def test_synthetic_hosts_are_clearly_fake():
    hosts = bench.synthetic_hosts(300, 7)
    assert hosts and all(h.mac.startswith("02:fb:") and h.ip.startswith("10.200.") for h in hosts)
    assert len({h.mac for h in hosts}) == len(hosts)


def test_live_bench_is_read_only(cfg, conn, monkeypatch):
    Scanner(cfg, conn).run_once()
    before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    monkeypatch.setattr(bench, "_systemctl_show", lambda unit: {})
    report = bench.run_live(cfg.db_path, window=0, log=lambda *_: None)
    assert report["scan"]["ok"] == 1 and report["devices"] > 0 and report["services"] == {}
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before


def test_bench_cli_writes_json(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    out = tmp_path / "r.json"
    assert cli.main(["bench", "--devices", "10", "--days", "1", "--scans", "2", "--api-reps", "1",
                     "--dir", str(tmp_path / "w"), "-o", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["mode"] == "synthetic" and data["host"]["fnm"]
    assert cli.main(["bench", "--devices", "0"]) == 2
