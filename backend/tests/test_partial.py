import dataclasses
import json
import os
import time

import httpx
import pytest

from mlbb_stats.datasets import HERO_TRENDS
from mlbb_stats.runner import run_one
from mlbb_stats.storage import clear_partial, load_partial, save_partial

from .factories import make_page, make_record, make_trend

PARAMS = {"rank": "all", "past-days": "30"}


class Boom(Exception):
    """Stands in for a crash or Ctrl+C in the middle of a run."""


def roster_page():
    return make_page([
        make_record(88, "Masha", 0.003755, 0.603844, 0.203138),
        make_record(45, "Argus", 0.005135, 0.573815, 0.01026),
    ])


def trend_for(path):
    hero_id = int(path.split("/")[3])
    return make_trend(hero_id, [("2026-11-11", 0.005, 0.6, 0.4)])


def test_partial_roundtrip(data_dirs):
    save_partial("hero_trends", "all_30", 88, {"x": 1})
    save_partial("hero_trends", "all_30", 45, {"x": 2})
    assert load_partial("hero_trends", "all_30") == {88: {"x": 1}, 45: {"x": 2}}
    clear_partial("hero_trends", "all_30")
    assert load_partial("hero_trends", "all_30") == {}


def test_stale_partial_files_are_ignored_and_removed(data_dirs):
    raw, _ = data_dirs
    save_partial("hero_trends", "all_30", 88, {"x": 1})
    path = raw / "_partial" / "hero_trends" / "all_30" / "88.json.gz"
    old = time.time() - 48 * 3600
    os.utime(path, (old, old))
    assert load_partial("hero_trends", "all_30") == {}
    assert not path.exists()


def test_corrupt_partial_file_is_dropped(data_dirs):
    raw, _ = data_dirs
    save_partial("hero_trends", "all_30", 88, {"x": 1})
    folder = raw / "_partial" / "hero_trends" / "all_30"
    (folder / "99.json.gz").write_bytes(b"not gzip at all")
    assert load_partial("hero_trends", "all_30") == {88: {"x": 1}}
    assert not (folder / "99.json.gz").exists()


def test_run_resumes_from_cached_heroes_after_a_crash(make_client, data_dirs):
    raw, out_dir = data_dirs
    calls = []
    state = {"crash": True}

    def handler(request):
        path = request.url.path
        if path == "/api/heroes/rank":
            return httpx.Response(200, json=roster_page())
        calls.append(path)
        if state["crash"] and path == "/api/heroes/88/trends":
            raise Boom
        return httpx.Response(200, json=trend_for(path))

    ds = dataclasses.replace(HERO_TRENDS, delay=0)
    client, _ = make_client(handler)

    with pytest.raises(Boom):
        run_one(client, ds, PARAMS)
    assert calls == ["/api/heroes/45/trends", "/api/heroes/88/trends"]

    state["crash"] = False
    calls.clear()
    run_one(client, ds, PARAMS)

    assert calls == ["/api/heroes/88/trends"]  # hero 45 came from the cache
    payload = json.loads((out_dir / "hero_trends" / "all_30.json").read_text(encoding="utf-8"))
    assert len(payload["trends"]) == 2
    assert not (raw / "_partial" / "hero_trends" / "all_30").exists()


def test_skipped_heroes_are_retried_on_the_next_run(make_client, data_dirs):
    raw, out_dir = data_dirs
    calls = []
    state = {"broken": True}

    def handler(request):
        path = request.url.path
        if path == "/api/heroes/rank":
            return httpx.Response(200, json=roster_page())
        calls.append(path)
        if state["broken"] and path == "/api/heroes/45/trends":
            return httpx.Response(404)
        return httpx.Response(200, json=trend_for(path))

    ds = dataclasses.replace(HERO_TRENDS, delay=0)
    client, _ = make_client(handler)
    output = out_dir / "hero_trends" / "all_30.json"

    run_one(client, ds, PARAMS)
    first = json.loads(output.read_text(encoding="utf-8"))
    assert first["skipped"] == [45]
    assert (raw / "_partial" / "hero_trends" / "all_30").exists()

    state["broken"] = False
    calls.clear()
    run_one(client, ds, PARAMS)

    assert calls == ["/api/heroes/45/trends"]  # only the one that failed
    second = json.loads(output.read_text(encoding="utf-8"))
    assert second["skipped"] == []
    assert len(second["trends"]) == 2
    assert not (raw / "_partial" / "hero_trends" / "all_30").exists()