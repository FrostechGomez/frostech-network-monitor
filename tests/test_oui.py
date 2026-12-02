"""MAC vendor database: IEEE parsing, prefix lengths, bundled vs downloaded, scanner use."""

import gzip
import os

import pytest

from fnm import arpscan, oui
from fnm.cli import main as fnmctl

MAL = """Registry,Assignment,Organization Name,Organization Address
MA-L,C0151B,Sony Interactive Entertainment Inc.,"1-7-1 Konan Minato-ku Tokyo JP 108-0075 "
MA-L,0050C2,IEEE Registration Authority,445 Hoes Lane Piscataway NJ US 08554
MA-L,70B3D5,IEEE Registration Authority,445 Hoes Lane Piscataway NJ US 08554
MA-L,286DDA,"Fiberhome Telecommunication Technologies Co.,LTD","No.5 DongXin Road Wuhan CN"
MA-L,BADROW
MA-L,ZZZZZZ,Not hex,
"""
MAM = """Registry,Assignment,Organization Name,Organization Address
MA-M,70B3D51,Example Medium Block,Somewhere
"""
MAS = """Registry,Assignment,Organization Name,Organization Address
MA-S,70B3D5123,Example Small Block,Somewhere
"""
IAB = """Registry,Assignment,Organization Name,Organization Address
IAB,0050C2CB8,Raith GmbH,Dortmund DE
"""


def _db(tmp_path, entries=None, date="2026-12-02"):
    entries = entries or {**oui.parse_ieee_csv(MAL, 6), **oui.parse_ieee_csv(MAM, 7),
                          **oui.parse_ieee_csv(MAS, 9), **oui.parse_ieee_csv(IAB, 9)}
    lines = [f"# FNM MAC vendor database · IEEE · {date}"] + [f"{p}\t{v}" for p, v in entries.items()]
    path = tmp_path / "oui.tsv.gz"
    path.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode()))
    return path


def test_parse_skips_placeholders_and_bad_rows():
    t = oui.parse_ieee_csv(MAL, 6)
    assert t == {"C0151B": "Sony Interactive Entertainment Inc.",
                 "286DDA": "Fiberhome Telecommunication Technologies Co.,LTD"}


def test_parse_rejects_wrong_file():
    with pytest.raises(oui.OuiError):
        oui.parse_ieee_csv("<html>not a csv</html>", 6)


def test_most_specific_prefix_wins(tmp_path):
    db = oui.load(_db(tmp_path))
    assert db.lookup("C0-15-1B-BD-50-62") == "Sony Interactive Entertainment Inc."
    assert db.lookup("70:b3:d5:12:34:56") == "Example Small Block"      # 36-bit
    assert db.lookup("70:b3:d5:19:99:99") == "Example Medium Block"     # 28-bit
    assert db.lookup("70:b3:d5:ff:00:00") is None                       # only the IEEE placeholder
    assert db.lookup("00:50:c2:cb:8f:f8") == "Raith GmbH"               # IAB


def test_private_and_invalid_macs_have_no_vendor(tmp_path):
    db = oui.load(_db(tmp_path))
    assert db.lookup("c2:15:1b:bd:50:62") is None     # locally administered bit
    assert db.lookup("nonsense") is None
    assert db.lookup(None) is None


def test_build_roundtrip():
    data = oui.build({"C0151B": "Sony", "70B3D5123": "Small"})
    table, info = oui.parse_db(data)
    assert table == {"C0151B": "Sony", "70B3D5123": "Small"}
    assert info.startswith("FNM MAC vendor database")


def test_bundled_database_is_current_and_complete():
    db = oui.load(oui.BUNDLED)
    assert len(db) > 50000
    assert db.lookup("c0:15:1b:00:00:01") == "Sony Interactive Entertainment Inc."
    assert db.lookup("dc:a6:32:00:00:01") == "Raspberry Pi Trading Ltd"


def test_downloaded_copy_wins_only_when_newer(tmp_path, monkeypatch):
    bundled = tmp_path / "bundled"
    bundled.mkdir()
    monkeypatch.setattr(oui, "BUNDLED", _db(bundled, {"C0151B": "Bundled"}, "2026-12-02"))
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    oui._cache.clear()
    assert oui.lookup("c0:15:1b:00:00:01", data_dir) == "Bundled"
    _db(data_dir, {"C0151B": "Downloaded"}, "2027-01-15")
    assert oui.lookup("c0:15:1b:00:00:01", data_dir) == "Downloaded"
    _db(data_dir, {"C0151B": "Stale"}, "2026-01-01")
    os.utime(data_dir / "oui.tsv.gz", (1, 1))     # make sure the cache sees the change
    assert oui.lookup("c0:15:1b:00:00:01", data_dir) == "Bundled"


def test_corrupt_download_falls_back_to_bundled(tmp_path):
    (tmp_path / "oui.tsv.gz").write_bytes(b"not gzip")
    oui._cache.clear()
    assert oui.lookup("c0:15:1b:00:00:01", tmp_path) == "Sony Interactive Entertainment Inc."


def test_fetch_ieee_rejects_truncated_registry():
    with pytest.raises(oui.OuiError):
        oui.fetch_ieee(fetch=lambda url, t: MAL if "oui/oui.csv" in url else MAM)


def test_scanner_replaces_stale_arpscan_vendor():
    res = arpscan.ScanResult(
        hosts=[arpscan.Host("192.168.1.27", "c0:15:1b:bd:50:62", None),
               arpscan.Host("192.168.1.12", "0a:f0:d6:cf:d5:b6", None),
               arpscan.Host("192.168.1.5", "38:af:29:ae:63:74", "Zhejiang Dahua Technology Co., Ltd.")],
        duplicates=[], raw_lines=3)
    out = arpscan.with_vendors(res)
    assert [h.vendor for h in out.hosts] == [
        "Sony Interactive Entertainment Inc.", None, "Zhejiang Dahua Technology Co., Ltd."]


def test_engine_refreshes_vendor_of_known_device(conn):
    from fnm import engine
    engine.apply_scan(conn, [arpscan.Host("192.168.1.27", "c0:15:1b:bd:50:62", None)], ts=1000)
    engine.apply_scan(conn, [arpscan.Host("192.168.1.27", "c0:15:1b:bd:50:62", "Sony Interactive")], ts=2000)
    assert conn.execute("SELECT vendor FROM devices").fetchone()[0] == "Sony Interactive"
    engine.apply_scan(conn, [arpscan.Host("192.168.1.27", "c0:15:1b:bd:50:62", None)], ts=3000)
    assert conn.execute("SELECT vendor FROM devices").fetchone()[0] == "Sony Interactive"


def test_fnmctl_oui_lookup(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FNM_DATA_DIR", str(tmp_path))
    assert fnmctl(["oui", "lookup", "c0:15:1b:bd:50:62"]) == 0
    assert "Sony Interactive" in capsys.readouterr().out
    assert fnmctl(["oui"]) == 0
    assert "bundled" in capsys.readouterr().out
