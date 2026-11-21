import gzip
import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from .config import FRONTEND_DATA_DIR, RAW_DIR


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def save_raw(name: str, body: dict) -> Path:
    """Untouched API responses, gzipped. A parser change never loses data."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{name}_{utc_now():%Y%m%dT%H%M%SZ}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False)
    return path


def write_dataset(dataset: str, label: str, payload: dict) -> Path:
    folder = FRONTEND_DATA_DIR / dataset
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{label}.json"
    path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    return path


def rebuild_manifest() -> Path:
    """Index of everything exported, so the frontend can build its filters dynamically."""
    manifest: dict[str, list[dict]] = {}
    for folder in sorted(p for p in FRONTEND_DATA_DIR.iterdir() if p.is_dir()):
        entries = []
        for f in sorted(folder.glob("*.json")):
            meta = json.loads(f.read_text(encoding="utf-8"))
            entries.append({
                "file": f"{folder.name}/{f.name}",
                "params": meta["params"],
                "fetched_at": meta["fetched_at"],
            })
        manifest[folder.name] = entries
    path = FRONTEND_DATA_DIR / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path

def _match_dir(league: str) -> Path:
    return RAW_DIR / "matches" / league


def cached_match_ids(league: str) -> set[str]:
    folder = _match_dir(league)
    if not folder.exists():
        return set()
    return {p.name.removesuffix(".json.gz") for p in folder.glob("*.json.gz")}


def save_match_raw(league: str, match_id: str, body: dict) -> Path:
    folder = _match_dir(league)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{match_id}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False)
    return path


def load_cached_matches(league: str) -> list[dict]:
    folder = _match_dir(league)
    if not folder.exists():
        return []
    bodies = []
    for path in sorted(folder.glob("*.json.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            bodies.append(json.load(f))
    return bodies

PARTIAL_MAX_AGE_HOURS = 24


def _partial_dir(dataset: str, label: str) -> Path:
    return RAW_DIR / "_partial" / dataset / label


def save_partial(dataset: str, label: str, hero_id: int, body: dict) -> None:
    folder = _partial_dir(dataset, label)
    folder.mkdir(parents=True, exist_ok=True)
    with gzip.open(folder / f"{hero_id}.json.gz", "wt", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False)


def load_partial(
    dataset: str, label: str, max_age_hours: float = PARTIAL_MAX_AGE_HOURS
) -> dict[int, dict]:
    folder = _partial_dir(dataset, label)
    if not folder.exists():
        return {}
    cutoff = time.time() - max_age_hours * 3600
    found: dict[int, dict] = {}
    for path in folder.glob("*.json.gz"):
        if path.stat().st_mtime < cutoff:
            path.unlink()  # stale: left over from an older run
            continue
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                found[int(path.name.removesuffix(".json.gz"))] = json.load(f)
        except (OSError, EOFError, ValueError):
            path.unlink(missing_ok=True)  # half-written file from a crash
    return found


def clear_partial(dataset: str, label: str) -> None:
    shutil.rmtree(_partial_dir(dataset, label), ignore_errors=True)