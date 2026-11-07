import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

BASE = "https://arena.rone.dev"
# backend/src/mlbb_stats/export_rank.py -> repo root is parents[3]
OUT = Path(__file__).resolve().parents[3] / "frontend" / "public" / "data" / "hero_rank.json"


def main() -> None:
    r = httpx.get(BASE + "/api/heroes/rank", timeout=30)
    r.raise_for_status()
    records = r.json()["data"]["records"]

    heroes = []
    for rec in records:
        d = rec["data"]
        heroes.append({
            "id": d["main_heroid"],
            "name": d["main_hero"]["data"].get("name", f"Hero {d['main_heroid']}"),
            "pick": round(d["main_hero_appearance_rate"] * 100, 2),
            "win": round(d["main_hero_win_rate"] * 100, 2),
            "ban": round(d["main_hero_ban_rate"] * 100, 2),
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "heroes": heroes,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {len(heroes)} heroes to {OUT}")


if __name__ == "__main__":
    main()