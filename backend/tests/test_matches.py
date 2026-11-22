import json
from dataclasses import asdict

import httpx
import pytest

from mlbb_stats.esports import duration_seconds, hero_key, parse_match_details
from mlbb_stats.matches import sync_matches

from .factories import (
    make_game_team,
    make_match,
    make_match_detail,
    make_player,
    make_playoffs,
)


def detail_body(match_id, duration="20:00"):
    return make_match_detail(match_id, [(1, duration, [
        make_game_team("AE", True, 15, [make_player("Nino", "cici", 5, 1, 7, 12.0)]),
        make_game_team("BTR", False, 8, [make_player("Kiboy", "Fanny", 1, 6, 2, 0.5)]),
    ])])


def test_team_games_carry_result_kills_and_duration():
    team_games, _ = parse_match_details([detail_body("1108", "24:23")])
    assert [(t.team, t.won, t.kills) for t in team_games] == [("AE", True, 15), ("BTR", False, 8)]
    assert all(t.duration_seconds == 1463 for t in team_games)


def test_player_games_carry_team_result_and_items():
    _, players = parse_match_details([detail_body("1108")])
    nino = next(p for p in players if p.player == "Nino")
    assert (nino.team, nino.won, nino.hero, nino.hero_key) == ("AE", True, "cici", "cici")
    assert (nino.kills, nino.deaths, nino.assists) == (5, 1, 7)
    assert nino.item_ids == ("3001", "2302")
    assert nino.emblem_id == "20007"


def test_player_rows_hold_no_image_urls():
    _, players = parse_match_details([detail_body("1108")])
    assert "http" not in json.dumps([asdict(p) for p in players])


def test_body_without_games_gives_nothing():
    assert parse_match_details([{"match_id": "1"}]) == ([], [])


@pytest.mark.parametrize(
    "text, expected",
    [("24:23", 1463), ("1:02:03", 3723), ("", None), (None, None), ("soon", None)],
)
def test_duration_seconds(text, expected):
    assert duration_seconds(text) == expected


def test_hero_key_normalises_names():
    assert hero_key("Chang'e") == hero_key("change") == "change"
    assert hero_key("Popol and Kupa") == "popolandkupa"
    assert hero_key("X.Borg") == "xborg"
    assert hero_key(None) is None
    assert hero_key("!!!") is None


def test_real_match_sample_still_parses(load_sample):
    team_games, players = parse_match_details([load_sample("esports_match_sample")])
    assert team_games
    games = {(t.match_id, t.game) for t in team_games}
    assert len(team_games) == 2 * len(games)
    assert len(players) == 10 * len(games)
    for key in games:
        assert sum(t.won for t in team_games if (t.match_id, t.game) == key) == 1
    assert all(p.hero_key for p in players)


def league_handler(detail_calls, fail_ids=()):
    def handler(request):
        path = request.url.path
        if path == "/api/esports/id/schedule":
            body = {"weeks": [{"week": 1, "days": [{"day": None, "label": "Fri", "matches": [
                make_match("1", "AE", "ONIC", 2, 0, "team1"),
                make_match("2", "BTR", "EVOS", None, None, None, status="upcoming"),
            ]}]}]}
        elif path == "/api/esports/id/playoffs":
            body = make_playoffs(
                [("AE", 1, 0)],
                [("Sat", [make_match("3", "AE", "BTR", 3, 1, "team1")])],
            )
        elif path.startswith("/api/esports/id/matches/"):
            match_id = path.rsplit("/", 1)[1]
            detail_calls.append(match_id)
            if match_id in fail_ids:
                return httpx.Response(404)
            body = detail_body(match_id)
        else:
            return httpx.Response(404)
        return httpx.Response(200, json=body)

    return handler


def test_sync_fetches_only_missing_finished_matches(make_client, data_dirs):
    _, out_dir = data_dirs
    calls = []
    client, _ = make_client(league_handler(calls))

    sync_matches(client, "id", delay=0)
    assert sorted(calls) == ["1", "3"]  # "2" is upcoming

    sync_matches(client, "id", delay=0)
    assert sorted(calls) == ["1", "3"]  # cached, nothing refetched

    payload = json.loads((out_dir / "esports_matches" / "id.json").read_text(encoding="utf-8"))
    assert payload["params"] == {"league": "id"}
    assert {t["match_id"] for t in payload["team_games"]} == {"1", "3"}
    assert len(payload["player_games"]) == 4

    stats = json.loads((out_dir / "esports_pro_stats" / "id.json").read_text(encoding="utf-8"))
    assert stats["matches"] == 2
    assert stats["games"] == 2
    cici = next(h for h in stats["heroes"] if h["hero_key"] == "cici")
    assert (cici["games"], cici["wins"], cici["pick_rate"]) == (2, 2, 100.0)


def test_sync_reports_failed_match_and_retries_next_run(make_client, data_dirs):
    _, out_dir = data_dirs
    failing = {"3"}
    client, _ = make_client(league_handler([], failing))
    path = out_dir / "esports_matches" / "id.json"

    sync_matches(client, "id", delay=0)
    assert json.loads(path.read_text(encoding="utf-8"))["skipped"] == ["3"]

    failing.clear()
    sync_matches(client, "id", delay=0)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["skipped"] == []
    assert {t["match_id"] for t in payload["team_games"]} == {"1", "3"}

def test_sync_replaces_database_rows_instead_of_duplicating(make_client, data_dirs, conn):
    client, _ = make_client(league_handler([]))

    sync_matches(client, "id", delay=0, conn=conn)
    sync_matches(client, "id", delay=0, conn=conn)

    teams = conn.execute("SELECT COUNT(*) FROM esports_team_games WHERE league = 'id'")
    players = conn.execute("SELECT COUNT(*) FROM esports_player_games WHERE league = 'id'")
    assert teams.fetchone()[0] == 4
    assert players.fetchone()[0] == 4

def test_match_tables_use_the_declared_types(make_client, data_dirs, conn):
    client, _ = make_client(league_handler([]))
    sync_matches(client, "id", delay=0, conn=conn)

    declared = {
        r["name"]: r["type"] for r in conn.execute("PRAGMA table_info(esports_player_games)")
    }
    assert declared["kills"] == "INTEGER"
    assert declared["kda"] == "REAL"
    assert declared["won"] == "INTEGER"
    assert declared["league"] == "TEXT"