import argparse

from .charts import meta_scatter
from .client import ArenaClient
from .datasets import HERO_RANK
from .rank import parse_rank
from .runner import run_all, run_one
from .storage import rebuild_manifest


def _params(args: argparse.Namespace) -> dict[str, str]:
    return {k: getattr(args, k) for k in HERO_RANK.grid}


def cmd_export(args: argparse.Namespace) -> None:
    with ArenaClient() as client:
        run_one(client, HERO_RANK, _params(args))
    rebuild_manifest()


def cmd_export_all(args: argparse.Namespace) -> None:
    with ArenaClient() as client:
        run_all(client, HERO_RANK, delay=args.delay)


def cmd_chart(args: argparse.Namespace) -> None:
    with ArenaClient() as client:
        pages = client.paginate(HERO_RANK.path, **_params(args))
    heroes = parse_rank(pages)
    meta_scatter(heroes, min_pick=args.min_pick).write_html(args.out, auto_open=True)
    print(f"{len(heroes)} heroes -> {args.out}")


def add_filters(p: argparse.ArgumentParser) -> None:
    # Built from the dataset grid, so new filters show up as CLI flags automatically.
    for key, values in HERO_RANK.grid.items():
        p.add_argument(f"--{key}", choices=values, default=HERO_RANK.defaults[key])


def main() -> None:
    parser = argparse.ArgumentParser(prog="mlbb-stats")
    sub = parser.add_subparsers(dest="command", required=True)

    export = sub.add_parser("export", help="fetch one filter combination")
    add_filters(export)
    export.set_defaults(func=cmd_export)

    export_all = sub.add_parser("export-all", help="fetch every filter combination")
    export_all.add_argument("--delay", type=float, default=1.0)
    export_all.set_defaults(func=cmd_export_all)

    chart = sub.add_parser("chart", help="open the meta scatter chart in the browser")
    add_filters(chart)
    chart.add_argument("--min-pick", type=float, default=0.0)
    chart.add_argument("--out", default="hero_meta.html")
    chart.set_defaults(func=cmd_chart)

    args = parser.parse_args()
    args.func(args)