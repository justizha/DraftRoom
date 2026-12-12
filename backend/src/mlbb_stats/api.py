import json
import sqlite3
from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import drafts, queries
from .datasets import (
    ESPORTS_SCHEDULE,
    ESPORTS_STANDINGS,
    HERO_COMPAT,
    HERO_COUNTERS,
    HERO_LANES,
    HERO_RANK,
    HERO_ROLES,
    HERO_TRENDS,
    HEROES,
    LANES,
    LEAGUES,
    PLAYOFFS,
    ROLES,
    Dataset,
)
from .db import connect
from .models import PlayerGame
from .pro_stats import hero_stats, player_hero_stats, team_hero_stats
from .runner import label_for

CORS_ORIGINS = [
    "http://localhost:5173",  # Vite dev server
    "http://127.0.0.1:5173",
    "tauri://localhost",  # desktop app origins: confirm when we reach Tauri
    "http://tauri.localhost",
    "https://tauri.localhost",
]

MAX_DRAFT_BYTES = 100_000
MAX_BODY_BYTES = 1_000_000

class DraftIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    data: dict = Field(default_factory=dict)  # the frontend owns this structure

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value

    @field_validator("data")
    @classmethod
    def _data_not_huge(cls, value: dict) -> dict:
        size = len(json.dumps(value, ensure_ascii=False).encode("utf-8"))
        if size > MAX_DRAFT_BYTES:
            raise ValueError("draft data is too large (limit 100 KB)")
        return value


def _choice(value: str, allowed: list[str], name: str) -> str:
    if value not in allowed:
        raise HTTPException(422, f"{name} must be one of {allowed}")
    return value


def _meta(snapshot: sqlite3.Row) -> dict:
    return {
        "fetched_at": snapshot["fetched_at"],
        "params": json.loads(snapshot["params"]),
        "skipped": json.loads(snapshot["skipped"]),
    }


def _snapshot_or_404(conn: sqlite3.Connection, ds: Dataset, params: dict[str, str]):
    snapshot = queries.latest_snapshot(conn, ds.name, label_for(ds, params))
    if snapshot is None:
        flags = " ".join(f"--{k} {v}" for k, v in params.items())
        raise HTTPException(
            404, f"No data yet for {ds.name} {params}. Run: mlbb-stats export {ds.name} {flags}".rstrip()
        )
    return snapshot


def _hero_links(conn: sqlite3.Connection, ds: Dataset, hero_id: int, days: str, rank: str) -> dict:
    params = {
        "days": _choice(days, ds.grid["days"], "days"),
        "rank": _choice(rank, ds.grid["rank"], "rank"),
    }
    snapshot = _snapshot_or_404(conn, ds, params)
    links = queries.rows(conn, f"{ds.name}__links", snapshot["id"], hero_id=hero_id)
    return {**_meta(snapshot), "links": links}

def _memberships(
    conn: sqlite3.Connection, ds: Dataset, key: str, values: list[str]
) -> tuple[dict[int, list[str]], list[str]]:
    """hero id -> the roles (or lanes) it appears under, plus the filters with no data yet."""
    found: dict[int, list[str]] = {}
    missing: list[str] = []
    for value in values:
        snapshot = queries.latest_snapshot(conn, ds.name, label_for(ds, {key: value}))
        if snapshot is None:
            missing.append(value)
            continue
        for row in queries.rows(conn, f"{ds.name}__members", snapshot["id"]):
            found.setdefault(row["hero_id"], []).append(value)
    return found, missing

def _players(rows: list[dict]) -> list[PlayerGame]:
    names = [f.name for f in fields(PlayerGame)]
    players = []
    for row in rows:
        data = {n: row[n] for n in names}
        data["won"] = bool(data["won"])
        data["item_ids"] = tuple(json.loads(data["item_ids"] or "[]"))
        players.append(PlayerGame(**data))
    return players


def create_app(db_path: Path | str | None = None) -> FastAPI:
    connect(db_path, shared=True).close()  # set up the tables once, here
    app = FastAPI(title="DraftRoom API")

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "request body too large"}, status_code=413)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_conn() -> Iterator[sqlite3.Connection]:
        conn = connect(db_path, shared=True, init=False)
        try:
            yield conn
        finally:
            conn.close()

    Conn = Annotated[sqlite3.Connection, Depends(get_conn)]

    @app.get("/api/health")
    def health(conn: Conn):
        count = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        return {"status": "ok", "snapshots": count}

    @app.get("/api/datasets")
    def list_datasets(conn: Conn):
        rows = conn.execute(
            "SELECT dataset, label, COUNT(*) AS snapshots, MAX(fetched_at) AS latest "
            "FROM snapshots GROUP BY dataset, label ORDER BY dataset, label"
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- heroes ----
    @app.get("/api/heroes")
    def hero_list(conn: Conn):
        snapshot = _snapshot_or_404(conn, HEROES, {})
        roles, missing_roles = _memberships(conn, HERO_ROLES, "role", ROLES)
        lanes, missing_lanes = _memberships(conn, HERO_LANES, "lane", LANES)
        heroes = [
            {**h, "roles": roles.get(h["id"], []), "lanes": lanes.get(h["id"], [])}
            for h in queries.rows(conn, "heroes__heroes", snapshot["id"], order_by="name")
        ]
        return {
            **_meta(snapshot),
            "heroes": heroes,
            "missing_roles": missing_roles,
            "missing_lanes": missing_lanes,
        }
    
    @app.get("/api/hero-rank")
    def hero_rank(conn: Conn, days: str = "7", rank: str = "all"):
        params = {
            "days": _choice(days, HERO_RANK.grid["days"], "days"),
            "rank": _choice(rank, HERO_RANK.grid["rank"], "rank"),
        }
        snapshot = _snapshot_or_404(conn, HERO_RANK, params)
        return {**_meta(snapshot), "heroes": queries.rows(conn, "hero_rank__heroes", snapshot["id"])}

    @app.get("/api/heroes/{hero_id}/synergy")
    def synergy(hero_id: int, conn: Conn, days: str = "7", rank: str = "all"):
        params = {
            "days": _choice(days, HERO_RANK.grid["days"], "days"),
            "rank": _choice(rank, HERO_RANK.grid["rank"], "rank"),
        }
        snapshot = _snapshot_or_404(conn, HERO_RANK, params)
        rows = queries.rows(conn, "hero_rank__synergy", snapshot["id"], hero_id=hero_id)
        return {**_meta(snapshot), "synergy": rows}

    @app.get("/api/heroes/{hero_id}/counters")
    def counters(hero_id: int, conn: Conn, days: str = "7", rank: str = "all"):
        return _hero_links(conn, HERO_COUNTERS, hero_id, days, rank)

    @app.get("/api/heroes/{hero_id}/compat")
    def compat(hero_id: int, conn: Conn, days: str = "7", rank: str = "all"):
        return _hero_links(conn, HERO_COMPAT, hero_id, days, rank)

    @app.get("/api/heroes/{hero_id}/relations")
    def relations(hero_id: int, conn: Conn):
        snapshot = _snapshot_or_404(conn, HEROES, {})
        rows = queries.rows(conn, "heroes__relations", snapshot["id"], hero_id=hero_id)
        return {**_meta(snapshot), "relations": rows}

    @app.get("/api/heroes/{hero_id}/trends")
    def trends(hero_id: int, conn: Conn, rank: str = "all", past_days: str = "30"):
        params = {
            "rank": _choice(rank, HERO_TRENDS.grid["rank"], "rank"),
            "past-days": _choice(past_days, HERO_TRENDS.grid["past-days"], "past_days"),
        }
        snapshot = _snapshot_or_404(conn, HERO_TRENDS, params)
        rows = queries.rows(
            conn, "hero_trends__trends", snapshot["id"], order_by="date", hero_id=hero_id
        )
        return {**_meta(snapshot), "trends": rows}

    # ---- esports ----

    @app.get("/api/esports/{league}/standings")
    def standings(league: str, conn: Conn):
        _choice(league, LEAGUES, "league")
        snapshot = _snapshot_or_404(conn, ESPORTS_STANDINGS, {"league": league})
        rows = queries.rows(conn, "esports_standings__standings", snapshot["id"], order_by="rank")
        return {**_meta(snapshot), "standings": rows}

    @app.get("/api/esports/{league}/schedule")
    def schedule(league: str, conn: Conn):
        _choice(league, LEAGUES, "league")
        snapshot = _snapshot_or_404(conn, ESPORTS_SCHEDULE, {"league": league})
        rows = queries.rows(conn, "esports_schedule__matches", snapshot["id"])
        return {**_meta(snapshot), "matches": rows}

    @app.get("/api/esports/{league}/playoffs")
    def playoffs(league: str, conn: Conn):
        _choice(league, LEAGUES, "league")
        snapshot = _snapshot_or_404(conn, PLAYOFFS, {"league": league})
        return {
            **_meta(snapshot),
            "seeds": queries.rows(conn, "esports_playoffs__seeds", snapshot["id"]),
            "matches": queries.rows(conn, "esports_playoffs__matches", snapshot["id"]),
        }

    @app.get("/api/esports/{league}/pro-stats")
    def pro_stats(league: str, conn: Conn):
        rows = queries.rows(conn, "esports_player_games", league=league)
        if not rows:
            raise HTTPException(
                404, f"No pro match data for {league}. Run: mlbb-stats sync-matches --league {league}"
            )
        players = _players(rows)
        return {
            "league": league,
            "matches": len({p.match_id for p in players}),
            "games": len({(p.match_id, p.game) for p in players}),
            "heroes": hero_stats(players),
            "team_heroes": team_hero_stats(players),
            "player_heroes": player_hero_stats(players),
        }

    # ---- saved drafts ----

    @app.post("/api/drafts", status_code=201)
    def create_draft(body: DraftIn, conn: Conn):
        return drafts.create_draft(conn, body.name, body.data)

    @app.get("/api/drafts")
    def list_drafts(conn: Conn):
        return drafts.list_drafts(conn)

    @app.get("/api/drafts/{draft_id}")
    def get_draft(draft_id: int, conn: Conn):
        draft = drafts.get_draft(conn, draft_id)
        if draft is None:
            raise HTTPException(404, "draft not found")
        return draft

    @app.put("/api/drafts/{draft_id}")
    def update_draft(draft_id: int, body: DraftIn, conn: Conn):
        draft = drafts.update_draft(conn, draft_id, body.name, body.data)
        if draft is None:
            raise HTTPException(404, "draft not found")
        return draft

    @app.delete("/api/drafts/{draft_id}", status_code=204)
    def delete_draft(draft_id: int, conn: Conn):
        if not drafts.delete_draft(conn, draft_id):
            raise HTTPException(404, "draft not found")
        return Response(status_code=204)

    return app