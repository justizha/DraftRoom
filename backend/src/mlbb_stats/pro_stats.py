from collections import defaultdict

from .models import PlayerGame


def _tally(rows: list[PlayerGame], key) -> dict:
    """Group rows by key(row) -> {"hero": display name, "games": n, "wins": n}."""
    out: dict = {}
    for p in rows:
        entry = out.setdefault(key(p), {"hero": p.hero, "games": 0, "wins": 0})
        entry["games"] += 1
        entry["wins"] += p.won
    return out


def hero_stats(players: list[PlayerGame]) -> list[dict]:
    """Per hero: picks, wins, win rate, and the share of games it appeared in (either side)."""
    total_games = len({(p.match_id, p.game) for p in players})
    appeared_in: dict = defaultdict(set)
    for p in players:
        appeared_in[p.hero_key].add((p.match_id, p.game))
    rows = []
    for key, e in _tally(players, lambda p: p.hero_key).items():
        rows.append({
            "hero_key": key,
            "hero": e["hero"],
            "games": e["games"],
            "wins": e["wins"],
            "win_rate": round(100 * e["wins"] / e["games"], 2),
            "pick_rate": round(100 * len(appeared_in[key]) / total_games, 2),
        })
    return sorted(rows, key=lambda r: (-r["games"], r["hero_key"] or ""))


def team_hero_stats(players: list[PlayerGame]) -> list[dict]:
    rows = []
    for (team, key), e in _tally(players, lambda p: (p.team, p.hero_key)).items():
        rows.append({
            "team": team, "hero_key": key, "hero": e["hero"],
            "games": e["games"], "wins": e["wins"],
        })
    return sorted(rows, key=lambda r: (r["team"] or "", -r["games"], r["hero_key"] or ""))


def player_hero_stats(players: list[PlayerGame]) -> list[dict]:
    rows = []
    for (team, player, key), e in _tally(
        players, lambda p: (p.team, p.player, p.hero_key)
    ).items():
        rows.append({
            "team": team, "player": player, "hero_key": key, "hero": e["hero"],
            "games": e["games"], "wins": e["wins"],
        })
    return sorted(
        rows,
        key=lambda r: (r["team"] or "", r["player"] or "", -r["games"], r["hero_key"] or ""),
    )