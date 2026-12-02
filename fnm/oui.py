"""MAC vendor lookup from the IEEE registries.

FNM ships ``fnm/data/oui.tsv.gz`` (built from the IEEE MA-L, MA-M, MA-S and IAB
registries) so vendors do not depend on how old the system's arp-scan package
is. ``fnmctl oui update`` downloads a newer copy into the data directory, which
then takes precedence over the bundled one.

File format (gzip, UTF-8): comment lines start with ``#``; every other line is
``PREFIX<TAB>Vendor`` where PREFIX is 6, 7 or 9 upper-case hex digits (24, 28 or
36-bit assignment). The most specific prefix wins.
"""

from __future__ import annotations

import csv
import gzip
import io
import os
import re
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from .netutil import is_random_mac, normalize_mac

BUNDLED = Path(__file__).parent / "data" / "oui.tsv.gz"
FILENAME = "oui.tsv.gz"

# IEEE public registries (registry name, URL, prefix length in hex digits).
SOURCES = (
    ("MA-L", "https://standards-oui.ieee.org/oui/oui.csv", 6),
    ("MA-M", "https://standards-oui.ieee.org/oui28/mam.csv", 7),
    ("MA-S", "https://standards-oui.ieee.org/oui36/oui36.csv", 9),
    ("IAB", "https://standards-oui.ieee.org/iab/iab.csv", 9),
)
MAX_DOWNLOAD = 16 * 1024 * 1024
LENGTHS = (9, 7, 6)
# MA-L blocks the IEEE keeps to subdivide into MA-M/MA-S/IAB: not a real vendor.
_PLACEHOLDER = re.compile(r"^ieee registration authority$", re.I)
_HEX = re.compile(r"^[0-9A-F]+$")
_SPACES = re.compile(r"\s+")


class OuiError(RuntimeError):
    pass


def clean_vendor(name: str) -> str | None:
    name = _SPACES.sub(" ", (name or "").replace("\x00", "")).strip().strip('"').strip()
    if not name or _PLACEHOLDER.match(name) or name.lower() == "private":
        return None
    return name[:120]


def parse_ieee_csv(text: str, length: int) -> dict[str, str]:
    """Parse one IEEE registry CSV (Registry,Assignment,Organization Name,...)."""
    out: dict[str, str] = {}
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header or len(header) < 3 or "assignment" not in header[1].lower():
        raise OuiError("unexpected IEEE CSV header")
    for row in reader:
        if len(row) < 3:
            continue
        prefix = row[1].strip().upper()
        vendor = clean_vendor(row[2])
        if len(prefix) != length or not _HEX.match(prefix) or not vendor:
            continue
        out[prefix] = vendor
    return out


def build(entries: dict[str, str], source: str = "IEEE") -> bytes:
    lines = [f"# FNM MAC vendor database · {source} · {time.strftime('%Y-%m-%d', time.gmtime())}",
             f"# entries={len(entries)}"]
    lines += [f"{p}\t{v}" for p, v in sorted(entries.items())]
    return gzip.compress(("\n".join(lines) + "\n").encode("utf-8"), mtime=0)


def parse_db(data: bytes) -> tuple[dict[str, str], str]:
    table: dict[str, str] = {}
    header = ""
    for line in gzip.decompress(data).decode("utf-8").splitlines():
        if line.startswith("#"):
            header = header or line.lstrip("# ").strip()
            continue
        prefix, _, vendor = line.partition("\t")
        if len(prefix) in LENGTHS and vendor:
            table[prefix] = vendor
    return table, header


class Database:
    def __init__(self, table: dict[str, str], info: str = "", path: Path | None = None):
        self.table = table
        self.info = info
        self.path = path

    def lookup(self, mac: str | None) -> str | None:
        mac = normalize_mac(mac or "")
        if not mac or is_random_mac(mac):
            return None
        hexmac = mac.replace(":", "").upper()
        for n in LENGTHS:
            if (v := self.table.get(hexmac[:n])):
                return v
        return None

    def __len__(self) -> int:
        return len(self.table)


def load(path: Path) -> Database:
    table, info = parse_db(path.read_bytes())
    if not table:
        raise OuiError(f"{path}: empty vendor database")
    return Database(table, info, path)


_lock = threading.Lock()
_cache: dict[str, tuple[float, Database]] = {}


_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _date(db: Database) -> str:
    m = _DATE.search(db.info)
    return m.group(0) if m else ""


def _load_cached(path: Path) -> Database | None:
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    key = str(path)
    hit = _cache.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        db = load(path)
    except (OSError, ValueError, EOFError, OuiError):
        return None
    _cache[key] = (mtime, db)
    return db


def database(data_dir: Path | None = None) -> Database | None:
    """The newest usable database: one downloaded into ``data_dir`` or the bundled one.

    Cached per path and reloaded when the file changes, so ``fnmctl oui update``
    takes effect without restarting the scanner. A downloaded copy older than the
    bundled one (after upgrading FNM) is ignored.
    """
    with _lock:
        bundled = _load_cached(BUNDLED)
        local = _load_cached(Path(data_dir) / FILENAME) if data_dir is not None else None
    if local and (bundled is None or _date(local) >= _date(bundled)):
        return local
    return bundled or local


def lookup(mac: str | None, data_dir: Path | None = None) -> str | None:
    db = database(data_dir)
    return db.lookup(mac) if db else None


def _download(url: str, timeout: float) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "frostech-network-monitor"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https URLs)
        if not resp.geturl().startswith("https://standards-oui.ieee.org/"):
            raise OuiError(f"unexpected redirect to {resp.geturl()}")
        data = resp.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise OuiError(f"{url}: response too large")
    return data.decode("utf-8", errors="replace")


def fetch_ieee(timeout: float = 60.0, fetch=_download) -> dict[str, str]:
    entries: dict[str, str] = {}
    for name, url, length in SOURCES:
        part = parse_ieee_csv(fetch(url, timeout), length)
        if name == "MA-L" and len(part) < 10000:
            raise OuiError("MA-L registry looks truncated")
        entries.update(part)
    return entries


def write_atomic(path: Path, data: bytes, mode: int = 0o640, gid: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".oui-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.chmod(tmp, mode)
        if gid is not None:
            os.chown(tmp, -1, gid)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
