import pytest

from mlbb_stats.heroes import (
    parse_hero_list,
    parse_links,
    parse_positions,
    parse_relations,
    parse_trends,
)

from .factories import (
    make_hero_entry,
    make_links,
    make_page,
    make_position_entry,
    make_relations,
    make_trend,
)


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

def test_hero_list_gives_names_and_icons():
    page = make_page([make_hero_entry(88, "Masha"), make_hero_entry(45, "Argus", head=None)])
    heroes = parse_hero_list([page])
    assert [(h.id, h.name) for h in heroes] == [(88, "Masha"), (45, "Argus")]
    assert heroes[0].head == "https://example.test/h.png"
    assert heroes[1].head is None


def test_hero_list_deduplicates_and_falls_back_on_missing_names():
    entry = make_hero_entry(88, "x")
    entry["data"]["hero"]["data"]["name"] = None
    heroes = parse_hero_list([make_page([entry]), make_page([entry])])
    assert [(h.id, h.name) for h in heroes] == [(88, "Hero 88")]


def test_relations_can_be_read_from_the_hero_list_response():
    page = make_page([make_hero_entry(88, "Masha", assist=[93, 19, 0], strong=[15, 0], weak=[17])])
    rels = parse_relations([page])
    assert {(r.kind, r.target_id) for r in rels} == {
        ("assist", 93), ("assist", 19), ("strong", 15), ("weak", 17),
    }


def test_positions_keep_the_raw_codes():
    page = make_page([make_position_entry(88, "Masha", sortid=[2, 5], roadsort=[1, 3])])
    (p,) = parse_positions([page])
    assert (p.hero_id, p.name) == (88, "Masha")
    assert p.sortid == (2, 5)
    assert p.roadsort == (1, 3)


def test_positions_handle_missing_fields():
    entry = make_position_entry(88, "Masha")
    del entry["data"]["hero"]["data"]["sortid"]
    (p,) = parse_positions([make_page([entry])])
    assert p.sortid == ()


def test_real_hero_list_sample_still_parses(load_sample):
    page = load_sample("heroes_sample")
    heroes = parse_hero_list([page])
    assert heroes
    assert len({h.id for h in heroes}) == len(heroes)
    assert all(h.name for h in heroes)
    assert {r.kind for r in parse_relations([page])} <= {"assist", "strong", "weak"}


def test_real_positions_sample_still_parses(load_sample):
    positions = parse_positions([load_sample("heroes_positions_sample")])
    assert positions
    assert all(p.name and p.hero_id for p in positions)