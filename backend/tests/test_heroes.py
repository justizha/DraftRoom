import pytest

from mlbb_stats.heroes import parse_links, parse_relations, parse_trends

from .factories import make_links, make_page, make_relations, make_trend


def test_links_are_converted_to_percent():
    page = make_links(88, [(87, 0.044018, 0.453681, 0.00048)])
    (link,) = parse_links([page], "counter")
    assert (link.hero_id, link.other_id, link.kind) == (88, 87, "counter")
    assert link.boost == pytest.approx(4.4018)
    assert link.other_win == pytest.approx(45.3681)
    assert link.other_pick == pytest.approx(0.048)
    assert link.rank_code == "101"


def test_links_from_several_heroes_are_combined():
    pages = [
        make_links(1, [(2, 0.01, 0.5, 0.01)]),
        make_links(3, [(4, 0.02, 0.5, 0.01), (5, 0.03, 0.5, 0.01)]),
    ]
    assert len(parse_links(pages, "compat")) == 3


def test_relations_drop_empty_slots():
    page = make_relations(88, assist=[93, 19, 0], strong=[15, 75, 0, 0], weak=[17, 65, 0, 0])
    rels = parse_relations([page])
    assert {(r.kind, r.target_id) for r in rels} == {
        ("assist", 93), ("assist", 19),
        ("strong", 15), ("strong", 75),
        ("weak", 17), ("weak", 65),
    }


def test_trends_are_flattened_with_percent_values():
    page = make_trend(88, [
        ("2026-11-11", 0.005293, 0.586984, 0.433091),
        ("2026-11-10", 0.005344, 0.600394, 0.44246),
    ])
    points = parse_trends([page])
    assert [p.date for p in points] == ["2026-11-11", "2026-11-10"]
    assert points[0].pick == pytest.approx(0.5293)
    assert points[0].win == pytest.approx(58.6984)
    assert points[0].ban == pytest.approx(43.3091)


def test_empty_pages_are_fine():
    empty = make_page([])
    assert parse_links([empty], "counter") == []
    assert parse_relations([empty]) == []
    assert parse_trends([empty]) == []


def test_real_counters_sample_still_parses(load_sample):
    links = parse_links([load_sample("hero_counters_sample")], "counter")
    assert links
    for link in links:
        assert link.hero_id == 88
        assert 0 <= link.other_win <= 100
        assert 0 <= link.other_pick <= 100


def test_real_compat_sample_still_parses(load_sample):
    assert parse_links([load_sample("hero_compat_sample")], "compat")


def test_real_relations_sample_still_parses(load_sample):
    rels = parse_relations([load_sample("hero_relations_sample")])
    assert rels
    assert {r.kind for r in rels} <= {"assist", "strong", "weak"}
    assert all(r.target_id > 0 for r in rels)


def test_real_trends_sample_still_parses(load_sample):
    points = parse_trends([load_sample("hero_trends_sample")])
    assert points
    for p in points:
        assert len(p.date) == 10  # YYYY-MM-DD
        assert 0 <= p.win <= 100