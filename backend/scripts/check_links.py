"""Look at what the counters and compat data really contain.

Needs hero_rank, heroes, hero_counters and hero_compat exported with the same
days and rank (default label 7_all). From backend/:
  uv run python -X utf8 scripts/check_links.py [hero_id] [label]
"""
import sys
from collections import Counter
from contextlib import closing
from statistics import mean

from mlbb_stats import queries
from mlbb_stats.db import connect


def load(conn, dataset, label, section):
    snapshot = queries.latest_snapshot(conn, dataset, label)
    if snapshot is None:
        return None, []
    return snapshot, queries.rows(conn, f"{dataset}__{section}", snapshot["id"])


def gap_summary(name, gaps):
    if gaps:
        print(f"{name}: mean gap {mean(gaps):.3f}, max gap {max(gaps):.3f} ({len(gaps)} links)")
    else:
        print(f"{name}: nothing to compare")


def main() -> None:
    hero_id = int(sys.argv[1]) if len(sys.argv) > 1 else 88
    label = sys.argv[2] if len(sys.argv) > 2 else "7_all"
    with closing(connect()) as conn:
        _, ranks = load(conn, "hero_rank", label, "heroes")
        rank_by_id = {r["id"]: r for r in ranks}
        _, heroes = load(conn, "heroes", "default", "heroes")
        names = {h["id"]: h["name"] for h in heroes}

        for dataset in ("hero_counters", "hero_compat"):
            snapshot, links = load(conn, dataset, label, "links")
            print(f"\n=== {dataset} {label} ===")
            if snapshot is None:
                print(f"no snapshot yet: run `uv run mlbb-stats export {dataset} ...`")
                continue
            print(f"fetched {snapshot['fetched_at']}, skipped: {snapshot['skipped']}")

            per_hero = Counter(link["hero_id"] for link in links)
            print(f"heroes with data: {len(per_hero)} of {len(names)} known")
            print("partners per hero:", dict(sorted(Counter(per_hero.values()).items())))

            known = [link for link in links if link["other_id"] in rank_by_id]
            gap_summary(
                "partner win vs rank win",
                [abs(k["other_win"] - rank_by_id[k["other_id"]]["win"]) for k in known],
            )
            gap_summary(
                "partner pick vs rank pick",
                [abs(k["other_pick"] - rank_by_id[k["other_id"]]["pick"]) for k in known],
            )

            boosts = [link["boost"] for link in links]
            if boosts:
                negative = sum(1 for b in boosts if b < 0)
                print(f"boost: min {min(boosts):.2f}, max {max(boosts):.2f}, {negative} negative")

            mine = sorted((x for x in links if x["hero_id"] == hero_id), key=lambda x: -x["boost"])
            print(f"\n{names.get(hero_id, hero_id)}: {len(mine)} partners, highest boost first")
            for x in mine if len(mine) <= 12 else mine[:5] + mine[-3:]:
                other = names.get(x["other_id"], x["other_id"])
                print(f"  {other:<16} boost {x['boost']:>6.2f}   their win {x['other_win']:.1f}%")


if __name__ == "__main__":
    main()