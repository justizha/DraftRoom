from mlbb_stats.esports import parse_playoffs, parse_schedule, parse_standings

from .factories import make_match, make_playoffs, make_team


def sample():
    return make_playoffs(
        seeds=[("TLID", 12, 4), ("NAVI", 12, 4)],
        days=[
            ("Wed", [make_match("1108", "AE", "ONIC", 3, 1, "team1")]),
            ("Thu", [make_match("1110", "NAVI", "AE", 1, 3, "team2", round_="Round 2 Match 1")]),
        ],
    )


def test_seeds_are_parsed():
    seeds, _ = parse_playoffs([sample()])
    assert [(s.seed, s.team, s.wins, s.losses) for s in seeds] == [
        (1, "TLID", 12, 4),
        (2, "NAVI", 12, 4),
    ]


def test_matches_are_flattened_across_days():
    _, matches = parse_playoffs([sample()])
    assert [m.match_id for m in matches] == ["1108", "1110"]


def test_winner_is_resolved_to_a_team_name():
    _, matches = parse_playoffs([sample()])
    assert matches[0].winner == "AE"  # team1
    assert matches[1].winner == "AE"  # team2 in the second match


def test_unplayed_match_has_no_winner_or_score():
    page = make_playoffs(
        [("A", 1, 0)],
        [("Fri", [make_match("9", "A", "B", None, None, None, status="upcoming")])],
    )
    _, matches = parse_playoffs([page])
    assert matches[0].winner is None
    assert matches[0].score1 is None


def test_accepts_enveloped_response():
    wrapped = {"code": 0, "message": "OK", "data": sample()}
    assert parse_playoffs([wrapped]) == parse_playoffs([sample()])


def test_real_sample_still_parses(playoffs_sample):
    """Contract test: fails if the API changes shape when you refresh the fixture."""
    seeds, matches = parse_playoffs([playoffs_sample])
    assert seeds and matches
    for m in matches:
        assert m.match_id and m.team1 and m.team2
        if m.status == "finished":
            assert m.winner in (m.team1, m.team2)
            assert (m.score1 > m.score2) == (m.winner == m.team1)

def test_standings_are_parsed():
    body = {"standings": [
        {
            "rank": 1,
            "team": make_team("TLID"),
            "match_point": 20,
            "match_wl": {"win": 12, "lose": 4},
            "net_game_win": 14,
            "game_wl": {"win": 30, "lose": 16},
        },
    ]}
    (row,) = parse_standings([body])
    assert (row.rank, row.team, row.match_point) == (1, "TLID", 20)
    assert (row.match_wins, row.match_losses) == (12, 4)
    assert (row.net_game_win, row.game_wins, row.game_losses) == (14, 30, 16)


def test_schedule_flattens_weeks_and_keeps_week_number():
    body = {"weeks": [
        {"week": 1, "days": [{"day": None, "label": "Fri", "matches": [
            make_match("1", "AE", "ONIC", 2, 0, "team1"),
        ]}]},
        {"week": 2, "days": [{"day": None, "label": "Fri", "matches": [
            make_match("2", "BTR", "EVOS", 0, 2, "team2"),
        ]}]},
    ]}
    matches = parse_schedule([body])
    assert [(m.match_id, m.week) for m in matches] == [("1", 1), ("2", 2)]
    assert matches[1].winner == "EVOS"


def test_real_standings_sample_still_parses(standings_sample):
    rows = parse_standings([standings_sample])
    assert rows
    assert len({r.rank for r in rows}) == len(rows)
    assert all(r.team for r in rows)


def test_real_schedule_sample_still_parses(schedule_sample):
    """If the matches inside each day aren't shaped like playoffs, this fails."""
    matches = parse_schedule([schedule_sample])
    assert matches
    assert len({m.match_id for m in matches}) == len(matches)
    for m in matches:
        assert m.team1 and m.team2
        assert m.week is not None