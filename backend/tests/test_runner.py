import dataclasses
import gzip
import json

import httpx

from mlbb_stats.datasets import (
    ESPORTS_STANDINGS,
    HERO_RANK,
    HERO_TRENDS,
    HEROES,
    PLAYOFFS,
)
from mlbb_stats.runner import run_all, run_one

from .factories import (
    make_hero_entry,
    make_match,
    make_page,
    make_playoffs,
    make_record,
    make_trend,
)


def good_handler(request):
    page = make_page([
        make_record(88, "Masha", 0.003755, 0.603844, 0.203138, [(104, 0.037059), (53, 0.023378)]),
        make_record(45, "Argus", 0.005135, 0.573815, 0.01026, [(51, 0.02994)]),
    ])
    return httpx.Response(200, json=page)


def test_run_one_writes_json_and_raw(make_client, data_dirs):
    raw_dir, out_dir = data_dirs
    client, _ = make_client(good_handler)

    run_one(client, HERO_RANK, {"days": "7", "rank": "mythic"})

    payload = json.loads((out_dir / "hero_rank" / "7_mythic.json").read_text(encoding="utf-8"))
    assert payload["params"] == {"days": "7", "rank": "mythic"}
    assert len(payload["heroes"]) == 2
    assert len(payload["synergy"]) == 3

    raw_files = list(raw_dir.glob("*.json.gz"))
    assert len(raw_files) == 1
    with gzip.open(raw_files[0], "rt", encoding="utf-8") as f:
        raw = json.load(f)
    assert raw["params"] == {"days": "7", "rank": "mythic"}
    assert raw["pages"]


def test_run_all_keeps_going_and_reports_failures(make_client, data_dirs):
    _, out_dir = data_dirs

    def handler(request):
        params = request.url.params
        if params["days"] == "7" and params["rank"] == "mythic":
            return httpx.Response(500)
        return good_handler(request)

    ds = dataclasses.replace(
        HERO_RANK, grid={"days": ["1", "7"], "rank": ["all", "mythic"]}
    )
    client, _ = make_client(handler)

    failed = run_all(client, ds, delay=0)

    assert failed == [{"days": "7", "rank": "mythic"}]
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["hero_rank"]) == 3

def test_run_one_handles_unpaginated_templated_endpoint(make_client, data_dirs):
    _, out_dir = data_dirs
    paths, queries = [], []

    def handler(request):
        paths.append(request.url.path)
        queries.append(dict(request.url.params))
        page = make_playoffs(
            [("TLID", 12, 4)],
            [("Wed", [make_match("1108", "AE", "ONIC", 3, 1, "team1")])],
        )
        return httpx.Response(200, json=page)

    client, _ = make_client(handler)
    run_one(client, PLAYOFFS, {"league": "id"})

    assert paths == ["/api/esports/id/playoffs"]
    assert queries == [{}]  # league went into the path, nothing left for the query
    payload = json.loads((out_dir / "esports_playoffs" / "id.json").read_text(encoding="utf-8"))
    assert payload["params"] == {"league": "id"}
    assert len(payload["matches"]) == 1

def test_capture_only_dataset_saves_raw_but_no_output(make_client, data_dirs):
    raw_dir, out_dir = data_dirs
    ds = dataclasses.replace(ESPORTS_STANDINGS, capture_only=True)
    client, _ = make_client(lambda request: httpx.Response(200, json={"anything": [1, 2, 3]}))

    run_one(client, ds, {"league": "id"})

    assert len(list(raw_dir.glob("esports_standings_id_*.json.gz"))) == 1
    assert not (out_dir / "esports_standings").exists()

def test_per_hero_dataset_fetches_each_hero_and_reports_skipped(make_client, data_dirs):
    _, out_dir = data_dirs
    paths, queries = [], []

    def handler(request):
        path = request.url.path
        paths.append(path)
        if path == "/api/heroes/rank":
            return good_handler(request)  # roster: heroes 88 and 45
        queries.append(dict(request.url.params))
        if path == "/api/heroes/45/trends":
            return httpx.Response(404)
        return httpx.Response(200, json=make_trend(88, [("2026-11-11", 0.005, 0.6, 0.4)]))

    ds = dataclasses.replace(HERO_TRENDS, delay=0)
    client, _ = make_client(handler)

    run_one(client, ds, {"rank": "all", "past-days": "30"})

    assert "/api/heroes/88/trends" in paths
    assert "/api/heroes/45/trends" in paths
    assert {"rank": "all", "past-days": "30"} in queries
    payload = json.loads((out_dir / "hero_trends" / "all_30.json").read_text(encoding="utf-8"))
    assert payload["skipped"] == [45]
    assert len(payload["trends"]) == 1

def test_run_one_also_stores_a_snapshot_in_the_database(make_client, data_dirs, conn):
    client, _ = make_client(good_handler)

    run_one(client, HERO_RANK, {"days": "7", "rank": "mythic"}, conn=conn)

    snapshot = conn.execute("SELECT * FROM snapshots").fetchone()
    assert (snapshot["dataset"], snapshot["label"]) == ("hero_rank", "7_mythic")
    assert snapshot["source"].startswith("hero_rank_7_mythic_")
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__heroes").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM hero_rank__synergy").fetchone()[0] == 3

def test_heroes_dataset_stores_heroes_and_relations(make_client, data_dirs, conn):
    page = make_page([make_hero_entry(88, "Masha", assist=[93], strong=[15], weak=[17])])
    client, _ = make_client(lambda request: httpx.Response(200, json=page))

    run_one(client, HEROES, {}, conn=conn)

    assert conn.execute("SELECT name FROM heroes__heroes").fetchone()["name"] == "Masha"
    assert conn.execute("SELECT COUNT(*) FROM heroes__relations").fetchone()[0] == 3

def test_truncated_fetch_is_a_failure_and_stores_nothing(make_client, data_dirs, conn):
    _, out_dir = data_dirs

    def handler(request):
        page = make_page([make_record(1, "A", 0.01, 0.5, 0.0)], total=1000)
        return httpx.Response(200, json=page)

    ds = dataclasses.replace(HERO_RANK, grid={"days": ["7"], "rank": ["mythic"]})
    client, _ = make_client(handler)

    failed = run_all(client, ds, delay=0, conn=conn)

    assert failed == [{"days": "7", "rank": "mythic"}]
    assert not (out_dir / "hero_rank").exists()
    assert conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 0
