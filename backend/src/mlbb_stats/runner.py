import itertools
import sqlite3
import time

import httpx

from .client import ArenaClient
from .datasets import HERO_RANK, Dataset
from .db import store_snapshot
from .queries import stored_hero_ids
from .rank import parse_rank
from .storage import (
    clear_partial,
    load_partial,
    rebuild_manifest,
    save_partial,
    save_raw,
    utc_now,
    write_dataset,
)


def label_for(ds: Dataset, params: dict[str, str]) -> str:
    return "_".join(params[k] for k in ds.grid) or "default"


def hero_ids(client: ArenaClient, conn: sqlite3.Connection | None = None) -> list[int]:
    """The roster: the stored hero list when it's recent, otherwise the rank endpoint."""
    if conn is not None:
        stored = stored_hero_ids(conn)
        if stored:
            return stored
    pages = client.paginate(HERO_RANK.path, days="30", rank="all")
    return sorted(h.id for h in parse_rank(pages))


def fetch_pages(
    client: ArenaClient,
    ds: Dataset,
    params: dict[str, str],
    conn: sqlite3.Connection | None = None,
) -> tuple[list[dict], list[int]]:
    """Returns (pages, skipped hero ids). Params that appear in the path fill it in;
    the rest go in the query string."""
    query = {k: v for k, v in params.items() if "{" + k + "}" not in ds.path}
    if not ds.per_hero:
        path = ds.path.format(**params)
        pages = client.paginate(path, **query) if ds.paginated else [client.get(path, **query)]
        return pages, []

    label = label_for(ds, params)
    done = load_partial(ds.name, label)
    if done:
        print(f"  resuming {ds.name} {params}: {len(done)} heroes already fetched")
    ids = hero_ids(client, conn)
    pages_by_id: dict[int, dict] = {}
    skipped: list[int] = []
    for i, hero_id in enumerate(ids, 1):
        if hero_id in done:
            pages_by_id[hero_id] = done[hero_id]
            continue
        try:
            body = client.get(ds.path.format(hero_id=hero_id, **params), **query)
        except (httpx.HTTPError, RuntimeError, ValueError) as e:
            skipped.append(hero_id)
            print(f"  skip hero {hero_id}: {e}")
        else:
            pages_by_id[hero_id] = body
            save_partial(ds.name, label, hero_id, body)
        if i % 25 == 0 or i == len(ids):
            print(f"  {ds.name}: {i}/{len(ids)} heroes")
        time.sleep(ds.delay)
    return [pages_by_id[h] for h in sorted(pages_by_id)], skipped


def run_one(
    client: ArenaClient,
    ds: Dataset,
    params: dict[str, str],
    conn: sqlite3.Connection | None = None,
) -> None:
    label = label_for(ds, params)
    pages, skipped = fetch_pages(client, ds, params, conn=conn)
    raw_path = save_raw(
        f"{ds.name}_{label}", {"params": params, "skipped": skipped, "pages": pages}
    )
    if ds.per_hero and not skipped:
        clear_partial(ds.name, label)  # the raw snapshot now holds everything
    if ds.capture_only:
        print(f"ok    {ds.name} {params} -> raw captured")
        return
    parts = ds.build(pages)
    fetched_at = utc_now().isoformat()
    payload = {"fetched_at": fetched_at, "params": params, "skipped": skipped, **parts}
    write_dataset(ds.name, label, payload)
    if conn is not None:
        store_snapshot(
            conn, ds.name, label, params, fetched_at, parts, skipped, source=raw_path.name
        )
    counts = ", ".join(f"{len(v)} {k}" for k, v in parts.items())
    note = f" ({len(skipped)} heroes skipped)" if skipped else ""
    print(f"ok    {ds.name} {params} -> {counts}{note}")


def run_all(
    client: ArenaClient,
    ds: Dataset,
    delay: float = 1.0,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    ok, failed = 0, []
    for values in itertools.product(*ds.grid.values()):
        params = dict(zip(ds.grid, values))
        try:
            run_one(client, ds, params, conn=conn)
            ok += 1
        except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as e:
            failed.append(params)
            print(f"FAIL  {ds.name} {params}: {e}")
        time.sleep(delay)
    rebuild_manifest()
    print(f"{ds.name}: {ok} ok, {len(failed)} failed")
    return failed