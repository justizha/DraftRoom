import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .config import FRONTEND_DATA_DIR, RAW_DIR
from .models import HeroRank


def _now() -> datetime:
    return datetime.now(timezone.utc)


def save_raw(name: str, body: dict) -> Path:
    """Keep the untouched API response, so a parser change never loses data."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{name}_{_now():%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return path


def write_rank_json(heroes: list[HeroRank]) -> Path:
    FRONTEND_DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = FRONTEND_DATA_DIR / "hero_rank.json"
    payload = {
        "fetched_at": _now().isoformat(),
        "heroes": [asdict(h) for h in heroes],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path