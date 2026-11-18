import copy

import pytest

from mlbb_stats.datasets import HERO_RANK
from mlbb_stats.rank import RANK_CODES, parse_rank, parse_synergy

from .factories import make_page, make_record


def page_with_two_heroes():
    return make_page([
        make_record(88, "Masha", 0.003755, 0.603844, 0.203138, [(104, 0.037059), (53, 0.023378)]),
        make_record(45, "Argus", 0.005135, 0.573815, 0.01026, [(51, 0.02994)]),
    ])


def test_rank_rates_become_percent():
    heroes = parse_rank([page_with_two_heroes()])
    masha = next(h for h in heroes if h.id == 88)
    assert masha.name == "Masha"
    assert masha.pick == pytest.approx(0.3755)
    assert masha.win == pytest.approx(60.3844)
    assert masha.ban == pytest.approx(20.3138)


def test_rank_deduplicates_heroes_across_pages():
    page = page_with_two_heroes()
    assert len(parse_rank([page, page])) == 2


def test_rank_handles_empty_page():
    assert parse_rank([make_page([])]) == []


def test_rank_falls_back_when_name_is_missing():
    page = copy.deepcopy(page_with_two_heroes())
    page["data"]["records"][0]["data"]["main_hero"]["data"]["name"] = None
    heroes = parse_rank([page])
    assert next(h for h in heroes if h.id == 88).name == "Hero 88"


def test_synergy_edges_and_percent_conversion():
    edges = parse_synergy([page_with_two_heroes()])
    assert len(edges) == 3
    first = edges[0]
    assert (first.hero_id, first.partner_id) == (88, 104)
    assert first.boost == pytest.approx(3.7059)


def test_synergy_tolerates_missing_sub_hero():
    page = page_with_two_heroes()
    del page["data"]["records"][1]["data"]["sub_hero"]
    assert len(parse_synergy([page])) == 2


def test_real_sample_still_parses(rank_sample):
    """Contract test: if the API changes shape, this fails on the next fixture refresh."""
    heroes = parse_rank([rank_sample])
    edges = parse_synergy([rank_sample])
    assert heroes
    for h in heroes:
        assert h.name
        assert 0 <= h.pick <= 100
        assert 0 <= h.win <= 100
        assert 0 <= h.ban <= 100
    assert 0 < len(edges) <= 5 * len(heroes)

def test_rank_codes_cover_every_rank_filter():
    assert set(RANK_CODES.values()) == set(HERO_RANK.grid["rank"])