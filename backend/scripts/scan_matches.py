"""Summarise cached pro matches: data quality, plus which heroes the pros pick.

From backend/:  uv run python -X utf8 scripts/scan_matches.py [league]
"""
import json
import sys
from collections import Counter

from mlbb_stats.config import FRONTEND_DATA_DIR
from mlbb_stats.esports import hero_key, parse_match_details
from mlbb_stats.storage import load_cached_matches

NUMERIC = ("kills", "deaths", "assists", "kda", "gold", "damage_dealt", "damage_taken", "tower_damage")


def roster_keys() -> set[str]:
    path = FRONTEND_DATA_DIR / "hero_rank" / "30_all.json"
    if not path.exists():
        return set()
    heroes = json.loads(path.read_text(encoding="utf-8"))["heroes"]
    return {hero_key(h["name"]) for h in heroes}


def main() -> None:
    league = sys.argv[1] if len(sys.argv) > 1 else "id"
    bodies = load_cached_matches(league)
    team_games, players = parse_match_details(bodies)
    games = {(t.match_id, t.game) for t in team_games}
    print(f"{len(bodies)} matches, {len(games)} games, {len(players)} player rows\n")

    # 1. does every game have 10 players and exactly one winning team?
    per_game = Counter((p.match_id, p.game) for p in players)
    odd = {k: n for k, n in per_game.items() if n != 10}
    print(f"games without exactly 10 player rows: {len(odd)}")
    winners = Counter((t.match_id, t.game) for t in team_games if t.won)
    print(f"games without exactly 1 winning team: {sum(1 for g in games if winners[g] != 1)}\n")

    # 2. missing numbers
    print("missing values per field:")
    for field in NUMERIC:
        missing = sum(1 for p in players if getattr(p, field) is None)
        print(f"  {field}: {missing}")
    print(f"  duration: {sum(1 for t in team_games if t.duration_seconds is None)}\n")

    # 3. fields that looked empty in the first sample: are they ever filled?
    filled: Counter = Counter()
    total_games = 0
    for body in bodies:
        for g in body.get("games") or []:
            total_games += 1
            for f in ("timeline_minutes", "highlights", "screenshots"):
                filled[f"game.{f}"] += bool(g.get(f))
            filled["game.duration_estimate"] += g.get("duration_estimate") is not None
            for t in g.get("teams") or []:
                filled["team.stats"] += bool(t.get("stats"))
                for p in t.get("players") or []:
                    filled["player.item_sequence"] += bool(p.get("item_sequence"))
                    filled["player.talents"] += bool(p.get("talents"))
    print(f"non-empty fields (games: {total_games}; team/player counts are rows):")
    for k, v in sorted(filled.items()):
        print(f"  {k}: {v}")

    # 4. hero names that don't match the roster
    roster = roster_keys()
    if roster:
        unknown = Counter(p.hero for p in players if p.hero_key not in roster)
        print(f"\nhero names not in the roster: {len(unknown)}")
        for name, n in unknown.most_common(15):
            print(f"  {name!r}: {n}")
    else:
        print("\n(no roster file found; run `uv run mlbb-stats export-all` first)")

    # 5. what the pros pick
    picks, wins = Counter(), Counter()
    for p in players:
        picks[p.hero_key] += 1
        wins[p.hero_key] += p.won
    print("\nmost picked heroes in pro play:")
    for key, n in picks.most_common(12):
        print(f"  {key:<14} {n:>3} picks  {100 * wins[key] / n:5.1f}% win")


if __name__ == "__main__":
    main()