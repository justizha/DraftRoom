"""Print the key structure of an API response (values replaced by type names).

From backend/:
  uv run python -X utf8 scripts/shape.py /api/esports/id/matches/1108
  uv run python -X utf8 scripts/shape.py data/probe/api_heroes_88_counters.json
"""
import json
import sys
from pathlib import Path

from mlbb_stats.client import ArenaClient


def shape(x, depth=0, max_depth=8):
    if depth >= max_depth:
        return "..."
    if isinstance(x, dict):
        return {k: shape(v, depth + 1, max_depth) for k, v in x.items()}
    if isinstance(x, list):
        if not x:
            return []
        return [f"{len(x)} items", shape(x[0], depth + 1, max_depth)]
    return type(x).__name__


def main() -> None:
    target = sys.argv[1]
    if target.startswith("/"):
        with ArenaClient() as client:
            body = client.get(target)
    else:
        body = json.loads(Path(target).read_text(encoding="utf-8"))
    print(json.dumps(shape(body), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()