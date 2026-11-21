import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

from .client import ArenaClient
from .config import BACKEND_ROOT
from .datasets import DATASETS
from .matches import MATCH_LEAGUES, sync_matches
from .runner import run_all
from .storage import rebuild_manifest

LOCK_PATH = BACKEND_ROOT / "data" / "daily.lock"
LOCK_MAX_AGE_HOURS = 6


class AlreadyRunning(Exception):
    pass


@contextmanager
def lock(path: Path = LOCK_PATH, max_age_hours: float = LOCK_MAX_AGE_HOURS) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and time.time() - path.stat().st_mtime > max_age_hours * 3600:
        path.unlink()  # left behind by a crashed run
    try:
        with path.open("x") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        raise AlreadyRunning(f"another run holds {path}") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def run_daily(
    client: ArenaClient,
    conn: sqlite3.Connection,
    delay: float = 1.0,
    per_hero: bool = False,
) -> list[str]:
    """Run every fetch once. Returns a description of each thing that failed."""
    failures: list[str] = []

    def run_group(per_hero_group: bool) -> None:
        for name, ds in DATASETS.items():
            if ds.per_hero != per_hero_group:
                continue
            for params in run_all(client, ds, delay=delay, conn=conn):
                failures.append(f"{name} {params}")

    run_group(False)  # cheap and important first
    for league in MATCH_LEAGUES:
        try:
            for match_id in sync_matches(client, league, conn=conn):
                failures.append(f"match {league}/{match_id}")
        except (httpx.HTTPError, RuntimeError, ValueError) as e:
            print(f"FAIL  esports_matches {league}: {e}")
            failures.append(f"matches {league}")
    if per_hero:
        run_group(True)  # slow, so last
    rebuild_manifest()
    return failures