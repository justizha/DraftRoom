import sqlite3
from datetime import UTC, datetime, timedelta

from .db import quote_ident, table_exists

ROSTER_MAX_AGE = timedelta(days=7)

def latest_snapshot(conn: sqlite3.Connection, dataset: str, label: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM snapshots WHERE dataset = ? AND label = ? "
        "ORDER BY fetched_at DESC, id DESC LIMIT 1",
        (dataset, label),
    ).fetchone()


def rows(
    conn: sqlite3.Connection,
    table: str,
    snapshot_id: int | None = None,
    order_by: str | None = None,
    **where,
) -> list[dict]:
    """Rows of `table`, optionally limited to one snapshot and/or column values.
    A table that doesn't exist yet just gives an empty list."""
    if not table_exists(conn, table):
        return []
    clauses: list[str] = []
    args: list = []
    if snapshot_id is not None:
        clauses.append("snapshot_id = ?")
        args.append(snapshot_id)
    for column, value in where.items():
        clauses.append(f"{quote_ident(column)} = ?")
        args.append(value)
    sql = f"SELECT * FROM {quote_ident(table)}"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    if order_by:
        sql += f" ORDER BY {quote_ident(order_by)}"
    out = []
    for row in conn.execute(sql, args):
        item = dict(row)
        item.pop("snapshot_id", None)
        out.append(item)
    return out

def stored_hero_ids(
    conn: sqlite3.Connection,
    max_age: timedelta = ROSTER_MAX_AGE,
    now: datetime | None = None,
) -> list[int]:
    """Hero ids from the latest stored hero list, or [] when there's no recent one."""
    snapshot = latest_snapshot(conn, "heroes", "default")
    if snapshot is None:
        return []
    try:
        fetched = datetime.fromisoformat(snapshot["fetched_at"])
    except ValueError:
        return []
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=UTC)
    if (now or datetime.now(UTC)) - fetched > max_age:
        return []
    return sorted(r["id"] for r in rows(conn, "heroes__heroes", snapshot["id"]))