import json
from pathlib import Path

import httpx
import pytest

from mlbb_stats.client import ArenaClient

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def make_client():
    """Client wired to a fake transport; sleeps are recorded, not performed."""

    def _make(handler):
        sleeps: list[float] = []
        client = ArenaClient(
            base_url="https://test.local",
            transport=httpx.MockTransport(handler),
            sleep=sleeps.append,
        )
        return client, sleeps

    return _make


@pytest.fixture
def data_dirs(tmp_path, monkeypatch):
    """Send all output into a temp folder so tests never touch your real data."""
    from mlbb_stats import storage

    raw = tmp_path / "raw"
    out = tmp_path / "public_data"
    out.mkdir()
    monkeypatch.setattr(storage, "RAW_DIR", raw)
    monkeypatch.setattr(storage, "FRONTEND_DATA_DIR", out)
    return raw, out


@pytest.fixture
def rank_sample() -> dict:
    path = FIXTURES / "hero_rank_sample.json"
    if not path.exists():
        pytest.skip("run `uv run python tests/refresh_sample.py` first")
    return json.loads(path.read_text(encoding="utf-8"))

@pytest.fixture
def playoffs_sample() -> dict:
    path = FIXTURES / "esports_playoffs_sample.json"
    if not path.exists():
        pytest.skip("copy data/probe/api_esports_id_playoffs.json to tests/fixtures/esports_playoffs_sample.json")
    return json.loads(path.read_text(encoding="utf-8"))

@pytest.fixture
def standings_sample() -> dict:
    path = FIXTURES / "esports_standings_sample.json"
    if not path.exists():
        pytest.skip("copy data/probe/api_esports_id_standings.json to tests/fixtures/esports_standings_sample.json")
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def schedule_sample() -> dict:
    path = FIXTURES / "esports_schedule_sample.json"
    if not path.exists():
        pytest.skip("copy data/probe/api_esports_id_schedule.json to tests/fixtures/esports_schedule_sample.json")
    return json.loads(path.read_text(encoding="utf-8"))

@pytest.fixture
def load_sample():
    def _load(name: str) -> dict:
        path = FIXTURES / f"{name}.json"
        if not path.exists():
            pytest.skip(f"missing tests/fixtures/{name}.json (copy it from data/probe/)")
        return json.loads(path.read_text(encoding="utf-8"))

    return _load

@pytest.fixture
def conn():
    from mlbb_stats.db import connect

    connection = connect(":memory:")
    yield connection
    connection.close(   )