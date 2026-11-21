import json
import sqlite3

from .storage import utc_now


def _to_dict(row: sqlite3.Row, with_data: bool = True) -> dict:
    out = {
        "id": row["id"],
        "name": row["name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if with_data:
        out["data"] = json.loads(row["data"])
    return out


def create_draft(conn: sqlite3.Connection, name: str, data: dict) -> dict:
    now = utc_now().isoformat()
    with conn:
        cur = conn.execute(
            "INSERT INTO drafts (name, data, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (name, json.dumps(data, ensure_ascii=False), now, now),
        )
    return get_draft(conn, cur.lastrowid)


def list_drafts(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM drafts ORDER BY updated_at DESC, id DESC").fetchall()
    return [_to_dict(r, with_data=False) for r in rows]


def get_draft(conn: sqlite3.Connection, draft_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    return _to_dict(row) if row else None


def update_draft(conn: sqlite3.Connection, draft_id: int, name: str, data: dict) -> dict | None:
    with conn:
        cur = conn.execute(
            "UPDATE drafts SET name = ?, data = ?, updated_at = ? WHERE id = ?",
            (name, json.dumps(data, ensure_ascii=False), utc_now().isoformat(), draft_id),
        )
    return get_draft(conn, draft_id) if cur.rowcount else None


def delete_draft(conn: sqlite3.Connection, draft_id: int) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM drafts WHERE id = ?", (draft_id,))
    return cur.rowcount > 0