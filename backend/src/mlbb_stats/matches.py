import sqlite3
import time
from dataclasses import asdict

import httpx

from .client import ArenaClient
from .db import replace_rows, schema_from_dataclass
from .esports import parse_match_details, parse_playoffs, parse_schedule
from .models import PlayerGame, TeamGame
from .pro_stats import hero_stats, player_hero_stats, team_hero_stats
from .storage import (
    cached_match_ids,
    load_cached_matches,
    save_match_raw,
    utc_now,
    write_dataset,
)

# Only these leagues have a numeric match_id endpoint (ph uses a slug, kh has none).
MATCH_LEAGUES = ["id", "my"]


def finished_match_ids(client: ArenaClient, league: str) -> list[str]:
    schedule = client.get(f"/api/esports/{league}/schedule")
    playoffs = client.get(f"/api/esports/{league}/playoffs")
    matches = parse_schedule([schedule]) + parse_playoffs([playoffs])[1]
    ids = {m.match_id for m in matches if m.status == "finished"}
    return sorted(ids, key=lambda s: (len(s), s))


def sync_matches(
    client: ArenaClient,
    league: str,
    delay: float = 0.5,
    conn: sqlite3.Connection | None = None,
) -> list[str]:
    """Fetch finished matches we don't have yet, then rebuild the league's output
    from every cached match. Returns the ids that failed (retried next run)."""
    have = cached_match_ids(league)
    todo = [m for m in finished_match_ids(client, league) if m not in have]
    skipped: list[str] = []
    for match_id in todo:
        try:
            body = client.get(f"/api/esports/{league}/matches/{match_id}")
            save_match_raw(league, match_id, body)
        except (httpx.HTTPError, RuntimeError, ValueError) as e:
            skipped.append(match_id)
            print(f"  skip match {match_id}: {e}")
        time.sleep(delay)

    bodies = load_cached_matches(league)
    team_games, player_games = parse_match_details(bodies)
    fetched_at = utc_now().isoformat()
    params = {"league": league}

    write_dataset("esports_matches", league, {
        "fetched_at": fetched_at,
        "params": params,
        "skipped": skipped,
        "team_games": [asdict(t) for t in team_games],
        "player_games": [asdict(p) for p in player_games],
    })
    write_dataset("esports_pro_stats", league, {
        "fetched_at": fetched_at,
        "params": params,
        "matches": len(bodies),
        "games": len({(t.match_id, t.game) for t in team_games}),
        "heroes": hero_stats(player_games),
        "team_heroes": team_hero_stats(player_games),
        "player_heroes": player_hero_stats(player_games),
    })
    if conn is not None:
        replace_rows(
            conn,
            "esports_team_games",
            [asdict(t) for t in team_games],
            column_types=schema_from_dataclass(TeamGame),
            league=league,
        )
        replace_rows(
            conn,
            "esports_player_games",
            [asdict(p) for p in player_games],
            column_types=schema_from_dataclass(PlayerGame),
            league=league,
        )
    print(
        f"ok    esports_matches {league}: {len(todo) - len(skipped)} new, "
        f"{len(skipped)} skipped, {len(player_games)} player rows total"
    )
    return skipped