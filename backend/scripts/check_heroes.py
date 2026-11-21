"""Check two assumptions about the hero endpoints.

Run after exporting heroes, hero_roles and hero_lanes. From backend/:
  uv run python -X utf8 scripts/check_heroes.py
"""
from contextlib import closing

from mlbb_stats import queries
from mlbb_stats.client import ArenaClient
from mlbb_stats.datasets import LANES, ROLES
from mlbb_stats.db import connect

SAMPLE_HEROES = (88, 45, 3)


def relations_match() -> None:
    print("1. Does /api/heroes carry the same relations as /api/heroes/{id}/relations?")
    with ArenaClient() as client:
        listing = client.paginate("/api/heroes")
        by_id = {
            rec["data"]["hero_id"]: rec["data"]["relation"]
            for body in listing
            for rec in body["data"]["records"]
        }
        print(f"   /api/heroes returned {len(by_id)} heroes")
        for hero_id in SAMPLE_HEROES:
            single = client.get(f"/api/heroes/{hero_id}/relations")
            single = single["data"]["records"][0]["data"]["relation"]
            verdict = "match" if single == by_id.get(hero_id) else "DIFFER"
            print(f"   hero {hero_id}: {verdict}")


def members(conn, dataset: str, values: list[str]) -> dict[str, set[int]]:
    found = {}
    for value in values:
        snapshot = queries.latest_snapshot(conn, dataset, value)
        rows = queries.rows(conn, f"{dataset}__members", snapshot["id"]) if snapshot else []
        found[value] = {r["hero_id"] for r in rows}
    return found


def coverage() -> None:
    print("\n2. Does every hero appear under at least one role and one lane?")
    with closing(connect()) as conn:
        snapshot = queries.latest_snapshot(conn, "heroes", "default")
        if snapshot is None:
            print("   no heroes snapshot yet: run `mlbb-stats export heroes`")
            return
        names = {
            h["id"]: h["name"] for h in queries.rows(conn, "heroes__heroes", snapshot["id"])
        }
        for label, dataset, values in (("role", "hero_roles", ROLES), ("lane", "hero_lanes", LANES)):
            found = members(conn, dataset, values)
            print(f"   heroes per {label}: " + ", ".join(f"{v} {len(ids)}" for v, ids in found.items()))
            covered = set().union(*found.values())
            lost = sorted(names[i] for i in set(names) - covered)
            print(f"   heroes with no {label}: {len(lost)} {lost[:10]}")
            counts = {}
            for ids in found.values():
                for i in ids:
                    counts[i] = counts.get(i, 0) + 1
            multi = sum(1 for n in counts.values() if n > 1)
            print(f"   heroes under more than one {label}: {multi}")


if __name__ == "__main__":
    relations_match()
    coverage()