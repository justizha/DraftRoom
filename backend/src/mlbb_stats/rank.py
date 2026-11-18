import time

from .client import ArenaClient
from .models import HeroRank, SynergyEdge

DAYS = ["1", "3", "7", "15", "30"]
RANK_CODES = {"101": "all", "5": "epic", "6": "legend", "7": "mythic", "8": "honor", "9": "glory"}


def _records(pages: list[dict]):
    for body in pages:
        yield from body["data"].get("records") or []


def parse_rank(pages: list[dict]) -> list[HeroRank]:
    seen: dict[int, HeroRank] = {}
    for rec in _records(pages):
        d = rec["data"]
        hero_id = d["main_heroid"]
        seen.setdefault(hero_id, HeroRank(
            id=hero_id,
            name=d["main_hero"]["data"].get("name") or f"Hero {hero_id}",
            pick=round(d["main_hero_appearance_rate"] * 100, 4),
            win=round(d["main_hero_win_rate"] * 100, 4),
            ban=round(d["main_hero_ban_rate"] * 100, 4),
        ))
    return list(seen.values())


def parse_synergy(pages: list[dict]) -> list[SynergyEdge]:
    edges = []
    for rec in _records(pages):
        d = rec["data"]
        for sub in d.get("sub_hero") or []:
            edges.append(SynergyEdge(
                hero_id=d["main_heroid"],
                partner_id=sub["heroid"],
                boost=round(sub["increase_win_rate"] * 100, 4),
            ))
    return edges


def fetch_rank(
    client: ArenaClient,
    days: str = "7",
    rank: str = "all",
    page_size: int = 100,
    max_pages: int = 20,
) -> tuple[list[dict], list[HeroRank]]:
    """Fetch every page. Returns (raw response bodies, parsed heroes)."""
    pages: list[dict] = []
    seen: dict[int, HeroRank] = {}
    for index in range(1, max_pages + 1):
        body = client.get(
            "/api/heroes/rank", days=days, rank=rank, size=page_size, index=index
        )
        pages.append(body)
        new = [h for h in parse_rank(body) if h.id not in seen]
        if not new:  # empty page, or the server repeated itself
            break
        seen.update({h.id: h for h in new})
        time.sleep(0.3)  # be gentle with a community-run API
    return pages, list(seen.values())
