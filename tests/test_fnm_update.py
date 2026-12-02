"""fnm-update only installs an archive that is really FNM at the expected version."""
import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "deploy/fnm-update.sh"


def _checker() -> str:
    # The archive check is the Python heredoc inside the shell script.
    return re.search(r"<<'EOF'.*?\n(.*?)\nEOF\n", SCRIPT.read_text(), re.S).group(1)


def _archive(path, files, links=()):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for name, target in links:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return path


def _fnm(version="0.6.0", top="frostech-network-monitor-0.6.0"):
    return {f"{top}/install.sh": b"", f"{top}/update.sh": b"", f"{top}/pyproject.toml": b"",
            f"{top}/fnm/__init__.py": f'__version__ = "{version}"\n'.encode()}


def _check(tmp_path, archive, version="0.6.0"):
    work = tmp_path / "work"
    work.mkdir()
    r = subprocess.run([sys.executable, "-", str(archive), str(work), version],
                       input=_checker(), text=True, capture_output=True)
    return r, work


def test_accepts_a_release(tmp_path):
    r, work = _check(tmp_path, _archive(tmp_path / "a.tgz", _fnm()))
    assert r.returncode == 0, r.stderr
    root = Path((work / "root").read_text())
    assert (root / "install.sh").is_file() and root.parent == work / "src"


@pytest.mark.parametrize("files,links,why", [
    (_fnm(version="0.5.9"), (), "version inside is 0.5.9"),
    ({k: v for k, v in _fnm().items() if not k.endswith("install.sh")}, (), "missing install.sh"),
    ({**_fnm(), "other/x": b""}, (), "unexpected layout"),
    ({**_fnm(), "frostech-network-monitor-0.6.0/../../evil": b"x"}, (), "unexpected layout"),
    (_fnm(), [("frostech-network-monitor-0.6.0/l", "/etc/passwd")], "unexpected file type"),
])
def test_rejects_anything_else(tmp_path, files, links, why):
    r, work = _check(tmp_path, _archive(tmp_path / "a.tgz", files, links))
    assert r.returncode != 0 and why in r.stderr
    assert not (work / "root").exists()
    assert not (tmp_path / "evil").exists()


def test_script_is_valid_bash():
    subprocess.run(["bash", "-n", str(SCRIPT)], check=True)
