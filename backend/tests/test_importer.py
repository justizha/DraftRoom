import gzip
import json

from mlbb_stats.importer import import_raw, parse_raw_name

from .factories import make_page, make_record


def write_raw(folder, name, body):
    folder.mkdir(parents=True, exist_ok=True)
    with gzip.open(folder / name, "wt", encoding="utf-8") as f:
        json.dump(body, f)


def raw_body():
    page = make_page([make_record(88, "Masha", 0.003755, 0.603844, 0.203138, [(104, 0.037059)])])
    return {"params": {"days": "7", "rank": "mythic"}, "skipped": [], "pages": [page]}


def test_parse_raw_name():
    assert parse_raw_name("hero_rank_7_mythic_20261107T105405Z.json.gz") == (
        "hero_rank",
        "2026-11-07T10:54:05+00:00",
    )
    assert parse_raw_name("esports_standings_id_20261107T105405Z.json.gz")[0] == "esports_standings"
    assert parse_raw_name("notes.json.gz") is None
    assert parse_raw_name("mystery_dataset_20261107T105405Z.json.gz") is None


def test_import_raw_loads_each_snapshot_once(conn, tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, "hero_rank_7_mythic_20261107T105405Z.json.gz", raw_body())

    assert import_raw(conn, raw) == (1, 0, 0)
    assert import_raw(conn, raw) == (0, 1, 0)

    snapshot = conn.execute("SELECT * FROM snapshots").fetchone()
    assert snapshot["label"] == "7_mythic"
    assert snapshot["fetched_at"] == "2026-11-07T10:54:05+00:00"
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__heroes").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__synergy").fetchone()[0] == 1


def test_import_raw_skips_unknown_and_broken_files(conn, tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, "notes.json.gz", {})
    write_raw(raw, "hero_rank_1_all_20261107T105405Z.json.gz", {"params": {"days": "1", "rank": "all"}})
    assert import_raw(conn, raw) == (0, 0, 2)


def test_import_raw_with_no_folder_does_nothing(conn, tmp_path):
    assert import_raw(conn, tmp_path / "nope") == (0, 0, 0)