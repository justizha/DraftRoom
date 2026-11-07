import itertools
import time

import httpx

from .client import ArenaClient
from .datasets import Dataset
from .storage import rebuild_manifest, save_raw, utc_now, write_dataset


def label_for(ds: Dataset, params: dict[str, str]) -> str:
    return "_".join(params[k] for k in ds.grid)


def run_one(client: ArenaClient, ds: Dataset, params: dict[str, str]) -> None:
    label = label_for(ds, params)
    pages = client.paginate(ds.path, **params)
    save_raw(f"{ds.name}_{label}", {"params": params, "pages": pages})
    parts = ds.build(pages)
    payload = {"fetched_at": utc_now().isoformat(), "params": params, **parts}
    write_dataset(ds.name, label, payload)
    counts = ", ".join(f"{len(v)} {k}" for k, v in parts.items())
    print(f"ok    {params} -> {counts}")


def run_all(client: ArenaClient, ds: Dataset, delay: float = 1.0) -> list[dict]:
    ok, failed = 0, []
    for values in itertools.product(*ds.grid.values()):
        params = dict(zip(ds.grid, values))
        try:
            run_one(client, ds, params)
            ok += 1
        except (httpx.HTTPError, RuntimeError, KeyError) as e:
            failed.append(params)
            print(f"FAIL  {params}: {e}")
        time.sleep(delay)
    rebuild_manifest()
    print(f"{ok} ok, {len(failed)} failed")
    return failed