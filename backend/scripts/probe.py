"""Fetch one sample of every endpoint and summarise its shape.

Run from backend/:  uv run python scripts/probe.py
Writes data/probe/*.json and data/probe/_summary.json
"""
import json
import re
import time

import httpx

from mlbb_stats.client import ArenaClient
from mlbb_stats.config import BACKEND_ROOT

OUT = BACKEND_ROOT / "data" / "probe"
HERO = "88"  # Masha. The API may want an id or a slug; the probe shows which.

PATHS = [
    "/api/heroes",
    "/api/heroes/positions",
    "/api/heroes/wallpapers",
    f"/api/heroes/{HERO}",
    f"/api/heroes/{HERO}/stats",
    f"/api/heroes/{HERO}/skill-combos",
    f"/api/heroes/{HERO}/wallpapers",
    f"/api/heroes/{HERO}/trends",
    f"/api/heroes/{HERO}/relations",
    f"/api/heroes/{HERO}/counters",
    f"/api/heroes/{HERO}/compatibility",
    "/api/academy/meta/version",
    "/api/academy/heroes/catalog",
    "/api/academy/roles",
    "/api/academy/equipment",
    "/api/academy/equipment/expanded",
    "/api/academy/spells",
    "/api/academy/emblems",
    "/api/academy/ranks",
    "/api/academy/recommended",
    "/api/academy/heroes",
    "/api/academy/heroes/ratings",
    f"/api/academy/heroes/{HERO}/stats",
    f"/api/academy/heroes/{HERO}/lane",
    f"/api/academy/heroes/{HERO}/win-rate/timeline",
    f"/api/academy/heroes/{HERO}/builds",
    f"/api/academy/heroes/{HERO}/counters",
    f"/api/academy/heroes/{HERO}/teammates",
    f"/api/academy/heroes/{HERO}/trends",
    f"/api/academy/heroes/{HERO}/recommended",
]
for league in ("id", "ph", "my", "kh"):
    for kind in ("schedule", "playoffs", "standings"):
        PATHS.append(f"/api/esports/{league}/{kind}")
        PATHS.append("/api/esports/id/matches/1108")

def shape(x, depth=0, max_depth=4):
    if depth >= max_depth:
        return "..."
    if isinstance(x, dict):
        return {k: shape(v, depth + 1, max_depth) for k, v in list(x.items())[:12]}
    if isinstance(x, list):
        return [f"{len(x)} items", shape(x[0], depth + 1, max_depth)] if x else []
    return type(x).__name__


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary: dict[str, object] = {}
    with ArenaClient() as client:
        for path in PATHS:
            name = re.sub(r"[^a-zA-Z0-9]+", "_", path.strip("/")).strip("_")
            try:
                body = client.get(path)
                (OUT / f"{name}.json").write_text(
                    json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8"
                )
                summary[path] = {"status": 200, "shape": shape(body)}
                print(f"200  {path}")
            except httpx.HTTPStatusError as e:
                summary[path] = {"status": e.response.status_code, "body": e.response.text[:300]}
                print(f"{e.response.status_code}  {path}")
            except Exception as e:  # noqa: BLE001 - probe must continue for unexpected failures
                summary[path] = {"error": repr(e)}
                print(f"ERR  {path}: {e!r}")
            time.sleep(0.5)
    (OUT / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSaved to {OUT}")


if __name__ == "__main__":
    main()