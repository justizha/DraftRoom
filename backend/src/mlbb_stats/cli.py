import argparse

from .charts import meta_scatter
from .client import ArenaClient
from .rank import fetch_rank
from .storage import save_raw, write_rank_json


def cmd_export(args: argparse.Namespace) -> None:
    with ArenaClient() as client:
        body, heroes = fetch_rank(client)
    raw = save_raw("hero_rank", body)
    out = write_rank_json(heroes)
    print(f"{len(heroes)} heroes | raw: {raw} | json: {out}")


def cmd_chart(args: argparse.Namespace) -> None:
    with ArenaClient() as client:
        _, heroes = fetch_rank(client)
    fig = meta_scatter(heroes, min_pick=args.min_pick)
    fig.write_html(args.out, auto_open=True)
    print(f"{len(heroes)} heroes -> {args.out}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="mlbb-stats")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("export", help="fetch hero rank, save raw snapshot + frontend JSON") \
        .set_defaults(func=cmd_export)

    chart = sub.add_parser("chart", help="open the meta scatter chart in the browser")
    chart.add_argument("--min-pick", type=float, default=0.0)
    chart.add_argument("--out", default="hero_meta.html")
    chart.set_defaults(func=cmd_chart)

    args = parser.parse_args()
    args.func(args)