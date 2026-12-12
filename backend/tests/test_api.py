from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from mlbb_stats import db
from mlbb_stats.api import create_app
from mlbb_stats.db import connect, replace_rows, store_snapshot
from mlbb_stats.esports import parse_match_details

from .factories import make_game_team, make_match_detail, make_player

OLD = "2026-11-01T10:00:00+00:00"
NEW = "2026-11-07T10:00:00+00:00"


@pytest.fixture
def client(tmp_path):
    path = tmp_path / "api.db"
    conn = connect(path)
    mythic = {"days": "7", "rank": "mythic"}
    store_snapshot(conn, "hero_rank", "7_mythic", mythic, OLD, {
        "heroes": [{"id": 88, "name": "Masha", "pick": 0.1, "win": 40.0, "ban": 1.0}],
    })
    store_snapshot(conn, "hero_rank", "7_mythic", mythic, NEW, {
        "heroes": [
            {"id": 88, "name": "Masha", "pick": 0.3755, "win": 60.3844, "ban": 20.3138},
            {"id": 45, "name": "Argus", "pick": 0.5135, "win": 57.3815, "ban": 1.026},
        ],
        "synergy": [
            {"hero_id": 88, "partner_id": 104, "boost": 3.7059},
            {"hero_id": 45, "partner_id": 51, "boost": 2.994},
        ],
    })
    store_snapshot(conn, "hero_counters", "7_all", {"days": "7", "rank": "all"}, NEW, {
        "links": [{
            "hero_id": 88, "other_id": 87, "kind": "counter", "boost": 4.4018,
            "other_win": 45.4, "other_pick": 0.05, "rank_code": "101",
        }],
    })
    store_snapshot(conn, "hero_trends", "all_30", {"rank": "all", "past-days": "30"}, NEW, {
        "trends": [
            {"hero_id": 88, "date": "2026-11-11", "pick": 0.5, "win": 58.7, "ban": 43.3, "rank_code": "101"},
            {"hero_id": 88, "date": "2026-11-10", "pick": 0.5, "win": 60.0, "ban": 44.2, "rank_code": "101"},
            {"hero_id": 45, "date": "2026-11-11", "pick": 0.5, "win": 55.0, "ban": 1.0, "rank_code": "101"},
        ],
    })
    store_snapshot(conn, "heroes", "default", {}, NEW, {
        "heroes": [
            {"id": 88, "name": "Masha", "head": "https://example.test/masha.png", "smallmap": None},
            {"id": 45, "name": "Argus", "head": None, "smallmap": None},
        ],
        "relations": [
            {"hero_id": 88, "kind": "assist", "target_id": 93},
            {"hero_id": 45, "kind": "weak", "target_id": 17},
        ],
    })
    for role, ids in {"tank": [45], "fighter": [88, 45]}.items():
        store_snapshot(conn, "hero_roles", role, {"role": role}, NEW, {
            "members": [{"hero_id": i, "name": "x", "sortid": [1], "roadsort": [2]} for i in ids],
        })
    store_snapshot(conn, "hero_lanes", "exp", {"lane": "exp"}, NEW, {
        "members": [{"hero_id": 88, "name": "Masha", "sortid": [1], "roadsort": [2]}],
    })
    store_snapshot(conn, "esports_standings", "id", {"league": "id"}, NEW, {
        "standings": [
            {"rank": 2, "team": "NAVI", "match_point": 18},
            {"rank": 1, "team": "TLID", "match_point": 20},
        ],
    })
    detail = make_match_detail("1", [(1, "20:00", [
        make_game_team("AE", True, 10, [make_player("Nino", "Cici")]),
        make_game_team("BTR", False, 5, [make_player("Kiboy", "Fanny")]),
    ])])
    _, players = parse_match_details([detail])
    replace_rows(conn, "esports_player_games", [asdict(p) for p in players], league="id")
    conn.close()
    return TestClient(create_app(path))


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "snapshots": 9}


def test_datasets_lists_each_label_with_its_snapshot_count(client):
    found = {(d["dataset"], d["label"]): d["snapshots"] for d in client.get("/api/datasets").json()}
    assert found[("hero_rank", "7_mythic")] == 2
    assert found[("esports_standings", "id")] == 1


def test_hero_rank_serves_the_latest_snapshot(client):
    body = client.get("/api/hero-rank?days=7&rank=mythic").json()
    assert body["fetched_at"] == NEW
    assert body["params"] == {"days": "7", "rank": "mythic"}
    assert [h["name"] for h in body["heroes"]] == ["Masha", "Argus"]
    assert body["heroes"][0]["win"] == pytest.approx(60.3844)
    assert "snapshot_id" not in body["heroes"][0]


def test_missing_snapshot_is_a_404_that_names_the_command(client):
    response = client.get("/api/hero-rank?days=1&rank=all")
    assert response.status_code == 404
    assert "mlbb-stats export hero_rank --days 1 --rank all" in response.json()["detail"]


def test_invalid_filter_value_is_a_422(client):
    assert client.get("/api/hero-rank?rank=bronze").status_code == 422


def test_synergy_is_limited_to_one_hero(client):
    body = client.get("/api/heroes/88/synergy?days=7&rank=mythic").json()
    assert [s["partner_id"] for s in body["synergy"]] == [104]


def test_counters_use_defaults_and_reject_unexported_filters(client):
    body = client.get("/api/heroes/88/counters").json()
    assert [(link["other_id"], link["kind"]) for link in body["links"]] == [(87, "counter")]
    assert client.get("/api/heroes/88/counters?days=3").status_code == 422


def test_relations_for_one_hero(client):
    body = client.get("/api/heroes/88/relations").json()
    assert [(r["kind"], r["target_id"]) for r in body["relations"]] == [("assist", 93)]


def test_trends_come_back_oldest_first(client):
    body = client.get("/api/heroes/88/trends?rank=all&past_days=30").json()
    assert [t["date"] for t in body["trends"]] == ["2026-11-10", "2026-11-11"]


def test_standings_are_sorted_by_rank(client):
    body = client.get("/api/esports/id/standings").json()
    assert [s["team"] for s in body["standings"]] == ["TLID", "NAVI"]


def test_standings_for_a_league_without_data_and_an_unknown_league(client):
    assert client.get("/api/esports/my/standings").status_code == 404
    assert client.get("/api/esports/xx/standings").status_code == 422


def test_pro_stats_are_computed_from_stored_games(client):
    body = client.get("/api/esports/id/pro-stats").json()
    assert (body["matches"], body["games"]) == (1, 1)
    cici = next(h for h in body["heroes"] if h["hero_key"] == "cici")
    assert (cici["games"], cici["wins"], cici["win_rate"]) == (1, 1, 100.0)


def test_pro_stats_without_matches_is_a_404(client):
    assert client.get("/api/esports/my/pro-stats").status_code == 404


def test_cors_allows_the_vite_dev_server(client):
    response = client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

def test_hero_list_includes_roles_and_lanes(client):
    body = client.get("/api/heroes").json()
    by_name = {h["name"]: h for h in body["heroes"]}
    assert by_name["Masha"]["roles"] == ["fighter"]
    assert by_name["Argus"]["roles"] == ["tank", "fighter"]
    assert by_name["Masha"]["lanes"] == ["exp"]
    assert by_name["Argus"]["lanes"] == []
    assert body["missing_roles"] == ["assassin", "mage", "marksman", "support"]
    assert body["missing_lanes"] == ["mid", "roam", "jungle", "gold"]


def test_hero_list_without_data_is_a_404_that_names_the_command(tmp_path):
    empty = TestClient(create_app(tmp_path / "empty.db"))
    response = empty.get("/api/heroes")
    assert response.status_code == 404
    assert "mlbb-stats export heroes" in response.json()["detail"]

def test_schema_is_set_up_once_at_startup_not_per_request(tmp_path, monkeypatch):
    calls = []
    real = db._init_schema

    def counting(conn):
        calls.append(1)
        real(conn)

    monkeypatch.setattr(db, "_init_schema", counting)
    client = TestClient(create_app(tmp_path / "once.db"))
    assert len(calls) == 1

    for _ in range(3):
        assert client.get("/api/health").status_code == 200
    assert len(calls) == 1