import json
import re
import sqlite3
from collections.abc import Sequence
from dataclasses import fields
from pathlib import Path
from typing import get_args, get_origin, get_type_hints

from .config import DB_PATH

SCHEMA_VERSION = 2
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _ident(name: str) -> str:
    """Quote an SQL identifier, refusing anything that isn't a plain name."""
    if not _IDENT.fullmatch(name):
        raise ValueError(f"unsafe SQL identifier: {name!r}")
    return f'"{name}"'


def quote_ident(name: str) -> str:
    return _ident(name)


def connect(
    path: Path | str | None = None, *, shared: bool = False, init: bool = True
) -> sqlite3.Connection:
    """shared=True lets a connection be used from another thread (the API needs this;
    each request still gets its own connection). init=False skips the schema setup,
    for callers that already did it once."""
    target = path if path is not None else DB_PATH
    if isinstance(target, Path):
        target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=not shared)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if isinstance(target, Path):
        conn.execute("PRAGMA journal_mode = WAL")
    if init:
        _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY,
            dataset TEXT NOT NULL,
            label TEXT NOT NULL,
            params TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            skipped TEXT NOT NULL DEFAULT '[]',
            source TEXT UNIQUE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS snapshots_lookup ON snapshots(dataset, label, fetched_at)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS drafts (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            data TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    # Only write the header when the version is behind: a read-only request
    # must not take the write lock.
    if conn.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()


def _adapt(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _declared_type(kinds: set[type]) -> str:
    if not kinds:
        # Only None seen so far. Declaring TEXT here would make SQLite turn later
        # numbers into text, so declare nothing and let values keep their type.
        return ""
    if kinds <= {bool, int}:
        return "INTEGER"
    if kinds <= {bool, int, float}:
        return "REAL"
    return "TEXT"


def _column_types(rows: list[dict]) -> dict[str, str]:
    kinds_by_column: dict[str, set[type]] = {}
    for row in rows:
        for key, value in row.items():
            kinds = kinds_by_column.setdefault(key, set())
            if value is not None:
                kinds.add(type(value))
    columns: dict[str, str] = {}
    for key, kinds in kinds_by_column.items():
        _ident(key)  # validates the name
        if key == "snapshot_id":
            raise ValueError("'snapshot_id' is a reserved column name")
        columns[key] = _declared_type(kinds)
    return columns


def _sql_type(annotation) -> str:
    if get_origin(annotation) in (tuple, list, dict):
        return "TEXT"  # stored as JSON
    args = [a for a in get_args(annotation) if a is not type(None)]
    base = args[0] if args else annotation
    if base in (bool, int):
        return "INTEGER"
    if base is float:
        return "REAL"
    return "TEXT"


def schema_from_dataclass(cls) -> dict[str, str]:
    """Explicit column types for a dataclass, so they don't depend on the rows seen first."""
    hints = get_type_hints(cls)
    return {f.name: _sql_type(hints[f.name]) for f in fields(cls)}


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _ensure_table(
    conn: sqlite3.Connection, table: str, columns: dict[str, str], snapshot: bool
) -> None:
    name = _ident(table)
    body = ", ".join(f"{_ident(c)} {t}".rstrip() for c, t in columns.items())
    if snapshot:
        body = (
            "snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE, "
            + body
        )
    conn.execute(f"CREATE TABLE IF NOT EXISTS {name} ({body})")
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({name})")}
    for column, sql_type in columns.items():
        if column not in existing:
            conn.execute(
                f"ALTER TABLE {name} ADD COLUMN {_ident(column)} {sql_type}".rstrip()
            )
    if snapshot:
        conn.execute(
            f"CREATE INDEX IF NOT EXISTS {_ident(table + '__snapshot')} "
            f"ON {name}(snapshot_id)"
        )


def _write_rows(
    conn: sqlite3.Connection,
    table: str,
    rows: list[dict],
    snapshot_id: int | None = None,
    column_types: dict[str, str] | None = None,
) -> None:
    columns = {**_column_types(rows), **(column_types or {})}
    _ensure_table(conn, table, columns, snapshot=snapshot_id is not None)
    names = list(columns)
    column_sql = ", ".join(_ident(n) for n in names)
    marks = ", ".join("?" for _ in names)
    if snapshot_id is not None:
        column_sql = "snapshot_id, " + column_sql
        marks = "?, " + marks
    sql = f"INSERT INTO {_ident(table)} ({column_sql}) VALUES ({marks})"
    data = []
    for row in rows:
        values = [_adapt(row.get(n)) for n in names]
        data.append(([snapshot_id] if snapshot_id is not None else []) + values)
    conn.executemany(sql, data)


def store_snapshot(
    conn: sqlite3.Connection,
    dataset: str,
    label: str,
    params: dict,
    fetched_at: str,
    parts: dict[str, list[dict]],
    skipped: Sequence = (),
    source: str | None = None,
) -> int | None:
    """Store one run. Returns the snapshot id, or None if `source` was already stored."""
    with conn:  # one transaction: all or nothing
        try:
            cur = conn.execute(
                "INSERT INTO snapshots (dataset, label, params, fetched_at, skipped, source) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    dataset,
                    label,
                    json.dumps(params, sort_keys=True),
                    fetched_at,
                    json.dumps(list(skipped)),
                    source,
                ),
            )
        except sqlite3.IntegrityError:
            return None
        snapshot_id = cur.lastrowid
        for section, rows in parts.items():
            if rows:
                _write_rows(conn, f"{dataset}__{section}", rows, snapshot_id)
    return snapshot_id


def replace_rows(
    conn: sqlite3.Connection,
    table: str,
    rows: list[dict],
    *,
    column_types: dict[str, str] | None = None,
    **scope,
) -> None:
    """Replace every row of `table` that matches `scope` (e.g. league="id") with `rows`.
    `column_types` pins explicit SQL types instead of inferring them from the rows."""
    if not scope:
        raise ValueError("replace_rows needs a scope, e.g. league='id'")
    full = [{**row, **scope} for row in rows]
    columns = _column_types(full) if full else {}
    for column, value in scope.items():
        columns.setdefault(column, _declared_type({type(value)}))
    if column_types:
        columns = {**columns, **column_types}
    with conn:
        if full or column_types:
            _ensure_table(conn, table, columns, snapshot=False)
        elif not table_exists(conn, table):
            return
        where = " AND ".join(f"{_ident(k)} = ?" for k in scope)
        conn.execute(
            f"DELETE FROM {_ident(table)} WHERE {where}",
            [_adapt(v) for v in scope.values()],
        )
        if full:
            _write_rows(conn, table, full, column_types=column_types)


def summary(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT dataset, COUNT(*) AS snapshots, MIN(fetched_at) AS first, MAX(fetched_at) AS last
        FROM snapshots GROUP BY dataset ORDER BY dataset
        """
    ).fetchall()


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    names = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    return {n: conn.execute(f"SELECT COUNT(*) FROM {_ident(n)}").fetchone()[0] for n in names}


def backup_db(conn: sqlite3.Connection, dest: Path) -> Path:
    """Consistent copy of the whole database, safe to run while it's in use."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(dest)
    try:
        conn.backup(target)
    finally:
        target.close()
    return dest