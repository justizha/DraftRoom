import dataclasses
import os
import time

import httpx
import pytest

from mlbb_stats import daily
from mlbb_stats.daily import AlreadyRunning, lock, run_daily
from mlbb_stats.datasets import HERO_RANK

from .factories import make_page, make_record


def good_handler(request):
    page = make_page([
        make_record(88, "Masha", 0.003755, 0.603844, 0.203138, [(104, 0.037059)]),
    ])
    return httpx.Response(200, json=page)


@pytest.fixture
def one_dataset(monkeypatch):
    ds = dataclasses.replace(HERO_RANK, grid={"days": ["7"], "rank": ["mythic"]})
    monkeypatch.setattr(daily, "DATASETS", {"hero_rank": ds})
    monkeypatch.setattr(daily, "MATCH_LEAGUES", [])


def test_lock_blocks_a_second_run(tmp_path):
    path = tmp_path / "daily.lock"
    with lock(path):
        with pytest.raises(AlreadyRunning):
            with lock(path):
                pass
    assert not path.exists()


def test_stale_lock_is_replaced(tmp_path):
    path = tmp_path / "daily.lock"
    path.write_text("123")
    old = time.time() - 10 * 3600
    os.utime(path, (old, old))
    with lock(path, max_age_hours=6):
        assert path.exists()
    assert not path.exists()


def test_run_daily_stores_a_snapshot_and_reports_no_failures(
    make_client, data_dirs, conn, one_dataset
):
    client, _ = make_client(good_handler)
    assert run_daily(client, conn, delay=0) == []
    assert conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 1


def test_run_daily_reports_failed_combinations(make_client, data_dirs, conn, one_dataset):
    client, _ = make_client(lambda request: httpx.Response(500))
    failures = run_daily(client, conn, delay=0)
    assert failures == ["hero_rank {'days': '7', 'rank': 'mythic'}"]