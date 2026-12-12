from datetime import UTC, datetime

from mlbb_stats.db import store_snapshot
from mlbb_stats.queries import stored_hero_ids

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def store_roster(conn, ids, fetched_at, source):
    heroes = [{"id": i, "name": f"H{i}", "head": None, "smallmap": None} for i in ids]
    store_snapshot(conn, "heroes", "default", {}, fetched_at, {"heroes": heroes}, source=source)


def test_no_stored_roster_gives_nothing(conn):
    assert stored_hero_ids(conn, now=NOW) == []


def test_a_recent_roster_is_returned_sorted(conn):
    store_roster(conn, [88, 45, 3], "2026-11-28T10:00:00+00:00", "a")
    assert stored_hero_ids(conn, now=NOW) == [3, 45, 88]


def test_an_old_roster_is_ignored(conn):
    store_roster(conn, [88], "2026-11-20T10:00:00+00:00", "a")  # 11 days old
    assert stored_hero_ids(conn, now=NOW) == []


def test_the_latest_snapshot_wins(conn):
    store_roster(conn, [1, 2], "2026-11-27T10:00:00+00:00", "a")
    store_roster(conn, [1, 2, 3], "2026-11-29T10:00:00+00:00", "b")
    assert stored_hero_ids(conn, now=NOW) == [1, 2, 3]


def test_an_unreadable_timestamp_is_treated_as_no_roster(conn):
    store_roster(conn, [88], "not a date", "a")
    assert stored_hero_ids(conn, now=NOW) == []