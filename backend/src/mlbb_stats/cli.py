import argparse

from .charts import meta_scatter
from .client import ArenaClient
from .datasets import DATASETS, HERO_RANK
from .rank import parse_rank
from .runner import run_all, run_one
from .storage import rebuild_manifest


def cmd_export(args: argparse.Namespace) -> None:
    ds = DATASETS[args.dataset]
    params = {k: getattr(args, k) for k in ds.grid}
    with ArenaClient() as client:
        run_one(client, ds, params)
    rebuild_manifest()

def cmd_export_all(args: argparse.Namespace) -> None:
    if args.dataset:
        names = [args.dataset]
    else:
        names = [n for n, d in DATASETS.items() if args.with_per_hero or not d.per_hero]
    with ArenaClient() as client:
        for name in names:
            run_all(client, DATASETS[name], delay=args.delay)


def cmd_chart(args: argparse.Namespace) -> None:
    params = {k: getattr(args, k) for k in HERO_RANK.grid}
    with ArenaClient() as client:
        pages = client.paginate(HERO_RANK.path, **params)
    heroes = parse_rank(pages)
    meta_scatter(heroes, min_pick=args.min_pick).write_html(args.out, auto_open=True)
    print(f"{len(heroes)} heroes -> {args.out}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="mlbb-stats")
    sub = parser.add_subparsers(dest="command", required=True)

    export = sub.add_parser("export", help="fetch one filter combination of a dataset")
    per_dataset = export.add_subparsers(dest="dataset", required=True)
    for name, ds in DATASETS.items():
        p = per_dataset.add_parser(name)
        for key, values in ds.grid.items():
            p.add_argument(f"--{key}", choices=values, default=ds.defaults[key])
        p.set_defaults(func=cmd_export)

    export_all = sub.add_parser("export-all", help="fetch every combination (all datasets by default)")
    export_all.add_argument("--dataset", choices=list(DATASETS))
    export_all.add_argument("--delay", type=float, default=1.0)
    export_all.add_argument(
        "--with-per-hero", action="store_true",
        help="also run per-hero datasets (hundreds of requests)",
    )
    export_all.set_defaults(func=cmd_export_all)

    chart = sub.add_parser("chart", help="open the hero meta scatter chart in the browser")
    for key, values in HERO_RANK.grid.items():
        chart.add_argument(f"--{key}", choices=values, default=HERO_RANK.defaults[key])
    chart.add_argument("--min-pick", type=float, default=0.0)
    chart.add_argument("--out", default="hero_meta.html")
    chart.set_defaults(func=cmd_chart)

    args = parser.parse_args()
    args.func(args)