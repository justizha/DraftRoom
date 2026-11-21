import sqlite3

from .db import quote_ident, table_exists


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