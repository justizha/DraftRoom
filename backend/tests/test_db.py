import json
import sqlite3

import pytest

from mlbb_stats.db import backup_db, replace_rows, store_snapshot, summary, table_counts


def snap(conn, parts, source=None, label="7_mythic", dataset="hero_rank"):
    return store_snapshot(
        conn, dataset, label, {"days": "7"}, "2026-11-07T10:00:00+00:00", parts, source=source
    )


def test_store_snapshot_writes_snapshot_and_rows(conn):
    sid = snap(conn, {"heroes": [{"id": 1, "name": "A", "win": 50.5}, {"id": 2, "name": "B", "win": 49.5}]})
    row = conn.execute("SELECT * FROM snapshots WHERE id = ?", (sid,)).fetchone()
    assert (row["dataset"], row["label"]) == ("hero_rank", "7_mythic")
    assert json.loads(row["params"]) == {"days": "7"}
    rows = conn.execute(
        "SELECT id, name, win FROM hero_rank__heroes WHERE snapshot_id = ?", (sid,)
    ).fetchall()
    assert [(r["id"], r["name"], r["win"]) for r in rows] == [(1, "A", 50.5), (2, "B", 49.5)]


def test_column_types_follow_the_values(conn):
    snap(conn, {"heroes": [{"id": 1, "name": "A", "win": 50.5, "won": True}]})
    types = {r["name"]: r["type"] for r in conn.execute("PRAGMA table_info(hero_rank__heroes)")}
    assert types["id"] == "INTEGER"
    assert types["win"] == "REAL"
    assert types["name"] == "TEXT"
    assert types["won"] == "INTEGER"


def test_same_source_is_stored_once(conn):
    first = snap(conn, {"heroes": [{"id": 1}]}, source="a.json.gz")
    second = snap(conn, {"heroes": [{"id": 1}]}, source="a.json.gz")
    assert first is not None
    assert second is None
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__heroes").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 1


def test_new_columns_are_added_later(conn):
    snap(conn, {"heroes": [{"id": 1}]}, source="a")
    snap(conn, {"heroes": [{"id": 2, "ban": 3.5}]}, source="b")
    rows = conn.execute("SELECT id, ban FROM hero_rank__heroes ORDER BY id").fetchall()
    assert [(r["id"], r["ban"]) for r in rows] == [(1, None), (2, 3.5)]


def test_lists_are_stored_as_json_and_bools_as_ints(conn):
    snap(conn, {"games": [{"id": 1, "items": ("3001", "2302"), "won": True}]})
    row = conn.execute("SELECT items, won FROM hero_rank__games").fetchone()
    assert json.loads(row["items"]) == ["3001", "2302"]
    assert row["won"] == 1


@pytest.mark.parametrize(
    "dataset, section, key",
    [
        ("hero_rank", "bad name", "a"),
        ("hero_rank", "heroes", "a b"),
        ("x; DROP TABLE snapshots", "heroes", "a"),
        ("hero_rank", "heroes", "snapshot_id"),
    ],
)
def test_unsafe_names_are_rejected_and_nothing_is_kept(conn, dataset, section, key):
    with pytest.raises(ValueError):
        store_snapshot(
            conn, dataset, "l", {}, "2026-01-01T00:00:00+00:00", {section: [{key: 1}]}
        )
    assert conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 0


def test_replace_rows_only_touches_its_own_scope(conn):
    replace_rows(
        conn, "esports_team_games",
        [{"match_id": "1", "won": True}, {"match_id": "2", "won": False}], league="id",
    )
    replace_rows(conn, "esports_team_games", [{"match_id": "9", "won": True}], league="my")
    replace_rows(conn, "esports_team_games", [{"match_id": "3", "won": True}], league="id")
    rows = conn.execute(
        "SELECT league, match_id FROM esports_team_games ORDER BY league, match_id"
    ).fetchall()
    assert [(r["league"], r["match_id"]) for r in rows] == [("id", "3"), ("my", "9")]


def test_replace_rows_with_nothing_and_no_table_is_a_noop(conn):
    replace_rows(conn, "esports_team_games", [], league="id")
    assert "esports_team_games" not in table_counts(conn)


def test_deleting_a_snapshot_deletes_its_rows(conn):
    sid = snap(conn, {"heroes": [{"id": 1}]})
    conn.execute("DELETE FROM snapshots WHERE id = ?", (sid,))
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__heroes").fetchone()[0] == 0


def test_summary_and_table_counts(conn):
    snap(conn, {"heroes": [{"id": 1}, {"id": 2}]}, source="a")
    (row,) = summary(conn)
    assert (row["dataset"], row["snapshots"]) == ("hero_rank", 1)
    assert table_counts(conn)["hero_rank__heroes"] == 2

def test_backup_copies_the_database(conn, tmp_path):
    snap(conn, {"heroes": [{"id": 1}]})
    dest = backup_db(conn, tmp_path / "backups" / "copy.db")
    copy = sqlite3.connect(dest)
    try:
        assert copy.execute("SELECT COUNT(*) FROM hero_rank__heroes").fetchone()[0] == 1
    finally:
        copy.close()
