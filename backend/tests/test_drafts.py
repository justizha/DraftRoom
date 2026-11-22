import pytest
from fastapi.testclient import TestClient

from mlbb_stats.api import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "drafts.db"))


def test_create_and_read_back(client):
    response = client.post(
        "/api/drafts", json={"name": "  Round 1  ", "data": {"blue_picks": [88, 45]}}
    )
    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Round 1"  # whitespace trimmed
    got = client.get(f"/api/drafts/{created['id']}").json()
    assert got["data"] == {"blue_picks": [88, 45]}


def test_list_has_no_data_and_newest_first(client):
    first = client.post("/api/drafts", json={"name": "first", "data": {"x": 1}}).json()
    second = client.post("/api/drafts", json={"name": "second"}).json()
    listing = client.get("/api/drafts").json()
    assert [d["id"] for d in listing] == [second["id"], first["id"]]
    assert set(listing[0]) == {"id", "name", "created_at", "updated_at"}


def test_update_changes_name_and_data(client):
    created = client.post("/api/drafts", json={"name": "old", "data": {"a": 1}}).json()
    response = client.put(
        f"/api/drafts/{created['id']}", json={"name": "new", "data": {"a": 2}}
    )
    assert response.status_code == 200
    updated = client.get(f"/api/drafts/{created['id']}").json()
    assert (updated["name"], updated["data"]) == ("new", {"a": 2})
    assert updated["updated_at"] >= created["updated_at"]
    assert updated["created_at"] == created["created_at"]


def test_delete(client):
    created = client.post("/api/drafts", json={"name": "gone"}).json()
    assert client.delete(f"/api/drafts/{created['id']}").status_code == 204
    assert client.get(f"/api/drafts/{created['id']}").status_code == 404
    assert client.delete(f"/api/drafts/{created['id']}").status_code == 404


def test_unknown_draft_is_a_404(client):
    assert client.get("/api/drafts/999").status_code == 404
    assert client.put("/api/drafts/999", json={"name": "x"}).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 121},
        {"name": "ok", "data": {"blob": "a" * 100_001}},
        {"data": {}},
    ],
)
def test_invalid_drafts_are_rejected(client, body):
    assert client.post("/api/drafts", json=body).status_code == 422

def test_draft_size_limit_counts_bytes_not_characters(client):
    fits = {"name": "ok", "data": {"text": "é" * 40_000}}      # about 80 KB as UTF-8
    too_big = {"name": "ok", "data": {"text": "é" * 60_000}}   # about 120 KB as UTF-8
    assert client.post("/api/drafts", json=fits).status_code == 201
    assert client.post("/api/drafts", json=too_big).status_code == 422


def test_oversized_request_body_gets_a_413_with_cors_headers(client):
    response = client.post(
        "/api/drafts",
        content=b"x" * 1_000_001,
        headers={"content-type": "application/json", "Origin": "http://localhost:5173"},
    )
    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"