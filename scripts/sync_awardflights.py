#!/usr/bin/env python3
"""Safely copy a separately generated awardflights results.csv into Home Assistant.

No SAS credentials, cookies, web scraping, or direct SAS calls. Run this
on the machine where the original awardflights application produces a CSV
file, with a Home Assistant /config path or shared volume mounted locally.

Usage:
    python3 scripts/sync_awardflights.py \
        /path/to/awardflights/results.csv /config/eurobonus/results.csv

The upstream source is ericmj/awardflights, maintained independently:
https://github.com/ericmj/awardflights
"""
from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import tempfile

MAX_BYTES = 8 * 1024 * 1024
REQUIRED = {"source", "departure", "arrival", "date", "cabin",
            "available_tickets", "points"}


def sync(source: Path, target: Path) -> int:
    if source.resolve() == target.resolve():
        raise ValueError("Source and destination must be different")
    if not source.is_file() or source.is_symlink():
        raise ValueError("Source must be an existing regular CSV file")
    original_stat = source.stat()
    data = source.read_bytes()
    if not data or len(data) > MAX_BYTES:
        raise ValueError("CSV is empty or larger than 8 MB")
    import io
    with io.StringIO(data.decode("utf-8-sig"), newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not REQUIRED.issubset(reader.fieldnames):
            raise ValueError("CSV does not contain required awardflights columns")
        rows = sum(1 for _ in reader)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=target.parent, prefix=".awardflights-", suffix=".tmp",
            delete=False
        ) as tmp:
            tmp_name = tmp.name
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.chmod(tmp_name, 0o600)
        # Preserve ORIGINAL export freshness. A stale upstream export cannot
        # be made "new" simply by copying it again.
        os.utime(tmp_name, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        # Atomic replacement avoids readers seeing partially written CSV.
        os.replace(tmp_name, target)
    finally:
        if tmp_name is not None and os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    count = sync(args.source, args.target)
    print(f"Copied {count} award itinerary rows to Home Assistant: {args.target}")


if __name__ == "__main__":
    main()
