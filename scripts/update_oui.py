#!/usr/bin/env python3
"""Regenerate the bundled MAC vendor database (fnm/data/oui.tsv.gz) from the IEEE.

Run before each release:  python scripts/update_oui.py
Or from CSVs already downloaded:  python scripts/update_oui.py --from-dir DIR
(DIR holds oui.csv, mam.csv, oui36.csv and iab.csv from standards-oui.ieee.org).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fnm import oui  # noqa: E402

FILES = {"MA-L": "oui.csv", "MA-M": "mam.csv", "MA-S": "oui36.csv", "IAB": "iab.csv"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from-dir", type=Path)
    ap.add_argument("-o", "--output", type=Path, default=oui.BUNDLED)
    args = ap.parse_args()
    if args.from_dir:
        files = {url: args.from_dir / FILES[name] for name, url, _ in oui.SOURCES}
        entries = oui.fetch_ieee(fetch=lambda url, _t: files[url].read_text(encoding="utf-8", errors="replace"))
    else:
        entries = oui.fetch_ieee()
    data = oui.build(entries)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"{args.output}: {len(entries)} prefixes, {len(data) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
