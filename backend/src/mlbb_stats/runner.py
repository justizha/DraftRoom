import itertools
import time

import httpx

from .client import ArenaClient
from .datasets import HERO_RANK, Dataset
from .rank import parse_rank
from .storage import rebuild_manifest, save_raw, utc_now, write_dataset


def label_for(ds: Dataset, params: dict[str, str]) -> str:
    return "_".join(params[k] for k in ds.grid) or "default"


def hero_ids(client: ArenaClient) -> list[int]:
    """The roster. Any filter returns every hero, so the choice here doesn't matter."""
    pages = client.paginate(HERO_RANK.path, days="30", rank="all")
    return sorted(h.id for h in parse_rank(pages))


def fetch_pages(
    client: ArenaClient, ds: Dataset, params: dict[str, str]
) -> tuple[list[dict], list[int]]:
    """Returns (pages, skipped hero ids). Params that appear in the path fill it in;
    the rest go in the query string."""
    query = {k: v for k, v in params.items() if "{" + k + "}" not in ds.path}
    if not ds.per_hero:
        path = ds.path.format(**params)
        pages = client.paginate(path, **query) if ds.paginated else [client.get(path, **query)]
        return pages, []

    pages: list[dict] = []
    skipped: list[int] = []
    for hero_id in hero_ids(client):
        try:
            pages.append(client.get(ds.path.format(hero_id=hero_id, **params), **query))
        except (httpx.HTTPError, RuntimeError, ValueError) as e:
            skipped.append(hero_id)
            print(f"  skip hero {hero_id}: {e}")
        time.sleep(ds.delay)
    return pages, skipped


def run_one(client: ArenaClient, ds: Dataset, params: dict[str, str]) -> None:
    label = label_for(ds, params)
    pages, skipped = fetch_pages(client, ds, params)
    save_raw(f"{ds.name}_{label}", {"params": params, "skipped": skipped, "pages": pages})
    if ds.capture_only:
        print(f"ok    {ds.name} {params} -> raw captured")
        return
    parts = ds.build(pages)
    payload = {
        "fetched_at": utc_now().isoformat(),
        "params": params,
        "skipped": skipped,
        **parts,
    }
    write_dataset(ds.name, label, payload)
    counts = ", ".join(f"{len(v)} {k}" for k, v in parts.items())
    note = f" ({len(skipped)} heroes skipped)" if skipped else ""
    print(f"ok    {ds.name} {params} -> {counts}{note}")


def run_all(client: ArenaClient, ds: Dataset, delay: float = 1.0) -> list[dict]:
    ok, failed = 0, []
    for values in itertools.product(*ds.grid.values()):
        params = dict(zip(ds.grid, values))
        try:
            run_one(client, ds, params)
            ok += 1
        except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as e:
            failed.append(params)
            print(f"FAIL  {ds.name} {params}: {e}")
        time.sleep(delay)
    rebuild_manifest()
    print(f"{ds.name}: {ok} ok, {len(failed)} failed")
    return failed