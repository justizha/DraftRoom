from mlbb_stats.esports import parse_match_details
from mlbb_stats.pro_stats import hero_stats, player_hero_stats, team_hero_stats

from .factories import make_game_team, make_match_detail, make_player


def sample_players():
    bodies = [make_match_detail("1", [
        (1, "20:00", [
            make_game_team("AE", True, 10, [make_player("Nino", "Cici"), make_player("Zy", "Atlas")]),
            make_game_team("BTR", False, 5, [make_player("Kiboy", "Fanny")]),
        ]),
        (2, "18:00", [
            make_game_team("AE", False, 4, [make_player("Nino", "Cici")]),
            make_game_team("BTR", True, 9, [make_player("Kiboy", "Fanny")]),
        ]),
    ])]
    return parse_match_details(bodies)[1]


def test_hero_stats_rates():
    rows = {r["hero_key"]: r for r in hero_stats(sample_players())}
    assert (rows["cici"]["games"], rows["cici"]["wins"]) == (2, 1)
    assert rows["cici"]["win_rate"] == 50.0
    assert rows["cici"]["pick_rate"] == 100.0  # appeared in both games
    assert rows["atlas"]["pick_rate"] == 50.0
    assert rows["atlas"]["win_rate"] == 100.0


def test_hero_stats_sorted_by_games_then_name():
    keys = [r["hero_key"] for r in hero_stats(sample_players())]
    assert keys == ["cici", "fanny", "atlas"]


def test_pick_rate_counts_a_game_once_even_if_both_teams_pick_the_hero():
    bodies = [make_match_detail("1", [(1, "20:00", [
        make_game_team("AE", True, 10, [make_player("A", "Cici")]),
        make_game_team("BTR", False, 5, [make_player("B", "Cici")]),
    ])])]
    (row,) = hero_stats(parse_match_details(bodies)[1])
    assert row["games"] == 2
    assert row["pick_rate"] == 100.0


def test_team_hero_stats_groups_by_team():
    rows = {(r["team"], r["hero_key"]): r for r in team_hero_stats(sample_players())}
    assert rows[("AE", "cici")]["games"] == 2
    assert rows[("BTR", "fanny")]["wins"] == 1
    assert ("BTR", "cici") not in rows


def test_player_hero_stats_groups_by_player():
    rows = {(r["player"], r["hero_key"]): r for r in player_hero_stats(sample_players())}
    assert rows[("Nino", "cici")]["games"] == 2
    assert rows[("Zy", "atlas")]["wins"] == 1


def test_empty_input_gives_empty_output():
    assert hero_stats([]) == []
    assert team_hero_stats([]) == []
    assert player_hero_stats([]) == []