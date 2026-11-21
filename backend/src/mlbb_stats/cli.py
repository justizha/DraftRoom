import argparse
from contextlib import closing

import httpx

from .charts import meta_scatter
from .client import ArenaClient
from .config import BACKUP_DIR
from .daily import AlreadyRunning, lock, run_daily
from .datasets import DATASETS, HERO_RANK
from .db import backup_db, connect, summary, table_counts
from .importer import import_raw
from .matches import MATCH_LEAGUES, sync_matches
from .rank import parse_rank
from .runner import run_all, run_one
from .storage import rebuild_manifest, utc_now


def cmd_export(args: argparse.Namespace) -> None:
    ds = DATASETS[args.dataset]
    params = {k: getattr(args, k) for k in ds.grid}
    with ArenaClient() as client, closing(connect()) as conn:
        run_one(client, ds, params, conn=conn)
    rebuild_manifest()


def cmd_export_all(args: argparse.Namespace) -> None:
    if args.dataset:
        names = [args.dataset]
    else:
        names = [n for n, d in DATASETS.items() if args.with_per_hero or not d.per_hero]
    with ArenaClient() as client, closing(connect()) as conn:
        for name in names:
            run_all(client, DATASETS[name], delay=args.delay, conn=conn)


def cmd_chart(args: argparse.Namespace) -> None:
    params = {k: getattr(args, k) for k in HERO_RANK.grid}
    with ArenaClient() as client:
        pages = client.paginate(HERO_RANK.path, **params)
    heroes = parse_rank(pages)
    meta_scatter(heroes, min_pick=args.min_pick).write_html(args.out, auto_open=True)
    print(f"{len(heroes)} heroes -> {args.out}")


def cmd_sync_matches(args: argparse.Namespace) -> None:
    leagues = [args.league] if args.league else MATCH_LEAGUES
    with ArenaClient() as client, closing(connect()) as conn:
        for league in leagues:
            try:
                sync_matches(client, league, delay=args.delay, conn=conn)
            except (httpx.HTTPError, RuntimeError, ValueError) as e:
                print(f"FAIL  esports_matches {league}: {e}")
    rebuild_manifest()


def cmd_import_raw(args: argparse.Namespace) -> None:
    with closing(connect()) as conn:
        imported, existing, skipped = import_raw(conn)
    print(f"{imported} imported, {existing} already in the database, {skipped} skipped")


def cmd_db_info(args: argparse.Namespace) -> None:
    with closing(connect()) as conn:
        for row in summary(conn):
            print(
                f"{row['dataset']:<20} {row['snapshots']:>4} snapshots  "
                f"{row['first']} -> {row['last']}"
            )
        print()
        for name, count in table_counts(conn).items():
            print(f"{name:<34} {count:>8} rows")


def cmd_daily(args: argparse.Namespace) -> None:
    try:
        with lock(), ArenaClient() as client, closing(connect()) as conn:
            failures = run_daily(
                client, conn, delay=args.delay, per_hero=args.with_per_hero
            )
    except AlreadyRunning as e:
        print(f"SKIP  {e}")
        raise SystemExit(2) from None
    if failures:
        print(f"\n{len(failures)} problems:")
        for item in failures:
            print(f"  {item}")
        raise SystemExit(1)
    print("daily run finished, no problems")


def cmd_backup(args: argparse.Namespace) -> None:
    keep = max(args.keep, 1)
    with closing(connect()) as conn:
        dest = backup_db(conn, BACKUP_DIR / f"mlbb_{utc_now():%Y%m%dT%H%M%SZ}.db")
    for old in sorted(BACKUP_DIR.glob("mlbb_*.db"))[:-keep]:
        old.unlink()
    print(f"backup written to {dest} ({keep} most recent kept)")


def cmd_serve(args: argparse.Namespace) -> None:
    import uvicorn

    from .api import create_app

    uvicorn.run(create_app(), host=args.host, port=args.port)


def main() -> None:
    parser = argparse.ArgumentParser(prog="mlbb-stats")
    sub = parser.add_subparsers(dest="command", required=True)

    export = sub.add_parser("export", help="fetch one filter combination of a dataset")
    per_dataset = export.add_subparsers(dest="dataset", required=True)
    for name, ds in DATASETS.items():
        p = per_dataset.add_parser(name)
        for key, values in ds.grid.items():
            p.add_argument(f"--{key}", dest=key, choices=values, default=ds.defaults[key])
        p.set_defaults(func=cmd_export)

    export_all = sub.add_parser(
        "export-all", help="fetch every combination (all datasets by default)"
    )
    export_all.add_argument("--dataset", choices=list(DATASETS))
    export_all.add_argument("--delay", type=float, default=1.0)
    export_all.add_argument(
        "--with-per-hero",
        action="store_true",
        help="also run per-hero datasets (hundreds of requests)",
    )
    export_all.set_defaults(func=cmd_export_all)

    chart = sub.add_parser("chart", help="open the hero meta scatter chart in the browser")
    for key, values in HERO_RANK.grid.items():
        chart.add_argument(f"--{key}", choices=values, default=HERO_RANK.defaults[key])
    chart.add_argument("--min-pick", type=float, default=0.0)
    chart.add_argument("--out", default="hero_meta.html")
    chart.set_defaults(func=cmd_chart)

    sync = sub.add_parser(
        "sync-matches", help="fetch details of finished pro matches not stored yet"
    )
    sync.add_argument("--league", choices=MATCH_LEAGUES)
    sync.add_argument("--delay", type=float, default=0.5)
    sync.set_defaults(func=cmd_sync_matches)

    import_cmd = sub.add_parser("import-raw", help="load saved raw snapshots into the database")
    import_cmd.set_defaults(func=cmd_import_raw)

    info = sub.add_parser("db-info", help="show what the database holds")
    info.set_defaults(func=cmd_db_info)

    daily_cmd = sub.add_parser("daily", help="run every fetch once (meant for the scheduler)")
    daily_cmd.add_argument("--delay", type=float, default=1.0)
    daily_cmd.add_argument(
        "--with-per-hero",
        action="store_true",
        help="also run the per-hero datasets (slow, meant for a weekly run)",
    )
    daily_cmd.set_defaults(func=cmd_daily)

    backup = sub.add_parser("backup", help="copy the database to data/backups/")
    backup.add_argument("--keep", type=int, default=10, help="how many backups to keep")
    backup.set_defaults(func=cmd_backup)

    serve = sub.add_parser("serve", help="run the local API for the frontend")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(func=cmd_serve)

    args = parser.parse_args()
    args.func(args)