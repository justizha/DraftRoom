import gzip
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import storage
from .datasets import DATASETS
from .db import store_snapshot
from .runner import label_for

_NAME = re.compile(r"^(?P<stem>.+)_(?P<ts>\d{8}T\d{6}Z)\.json\.gz$")


def parse_raw_name(filename: str) -> tuple[str, str] | None:
    """'hero_rank_7_mythic_20261107T105405Z.json.gz' -> ('hero_rank', '2026-11-07T10:54:05+00:00')"""
    match = _NAME.match(filename)
    if not match:
        return None
    stem = match["stem"]
    for name in sorted(DATASETS, key=len, reverse=True):
        if stem.startswith(name + "_"):
            when = datetime.strptime(match["ts"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            return name, when.isoformat()
    return None


def import_raw(conn: sqlite3.Connection, raw_dir: Path | None = None) -> tuple[int, int, int]:
    """Load saved raw snapshots into the database.
    Returns (imported, already there, skipped)."""
    folder = raw_dir if raw_dir is not None else storage.RAW_DIR
    if not folder.exists():
        return 0, 0, 0
    imported = existing = skipped = 0
    for path in sorted(folder.glob("*.json.gz")):
        parsed = parse_raw_name(path.name)
        if parsed is None or DATASETS[parsed[0]].capture_only:
            skipped += 1
            continue
        name, fetched_at = parsed
        ds = DATASETS[name]
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                raw = json.load(f)
            params = raw["params"]
            parts = ds.build(raw["pages"])
            label = label_for(ds, params)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"  skip {path.name}: {e}")
            skipped += 1
            continue
        snapshot_id = store_snapshot(
            conn, name, label, params, fetched_at, parts, raw.get("skipped", ()), source=path.name
        )
        if snapshot_id is None:
            existing += 1
        else:
            imported += 1
    return imported, existing, skipped  