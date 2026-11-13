import itertools
import time

import httpx

from .client import ArenaClient
from .datasets import Dataset
from .storage import rebuild_manifest, save_raw, utc_now, write_dataset


def label_for(ds: Dataset, params: dict[str, str]) -> str:
    return "_".join(params[k] for k in ds.grid)


def fetch_pages(client: ArenaClient, ds: Dataset, params: dict[str, str]) -> list[dict]:
    """Params that appear in the path (like {league}) fill it in; the rest go in the query."""
    path = ds.path.format(**params)
    query = {k: v for k, v in params.items() if "{" + k + "}" not in ds.path}
    if ds.paginated:
        return client.paginate(path, **query)
    return [client.get(path, **query)]


def run_one(client: ArenaClient, ds: Dataset, params: dict[str, str]) -> None:
    label = label_for(ds, params)
    pages = fetch_pages(client, ds, params)
    save_raw(f"{ds.name}_{label}", {"params": params, "pages": pages})
    if ds.capture_only:
        print(f"ok    {ds.name} {params} -> raw captured")
        return
    parts = ds.build(pages)
    payload = {"fetched_at": utc_now().isoformat(), "params": params, **parts}
    write_dataset(ds.name, label, payload)
    counts = ", ".join(f"{len(v)} {k}" for k, v in parts.items())
    print(f"ok    {ds.name} {params} -> {counts}")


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