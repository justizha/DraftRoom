"""Rebuild tests/fixtures/hero_rank_sample.json from your latest raw snapshot.

Run from backend/:  uv run python tests/refresh_sample.py
"""
import gzip
import json
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE.parent / "data" / "raw"
OUT = HERE / "fixtures" / "hero_rank_sample.json"
KEEP = 3


def main() -> None:
    files = list(RAW.glob("hero_rank_*.json.gz"))
    if not files:
        raise SystemExit("No raw hero_rank snapshots found. Run an export first.")
    latest = max(files, key=lambda p: p.stat().st_mtime)
    with gzip.open(latest, "rt", encoding="utf-8") as f:
        raw = json.load(f)
    page = raw["pages"][0]
    page["data"]["records"] = page["data"]["records"][:KEEP]
    page["data"]["total"] = KEEP
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(page, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{latest.name} -> {OUT} ({KEEP} heroes)")


if __name__ == "__main__":
    main()