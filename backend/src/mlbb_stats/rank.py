from .client import ArenaClient
from .models import HeroRank


def parse_rank(body: dict) -> list[HeroRank]:
    heroes = []
    for rec in body["data"]["records"]:
        d = rec["data"]
        hero_id = d["main_heroid"]
        heroes.append(HeroRank(
            id=hero_id,
            name=d["main_hero"]["data"].get("name") or f"Hero {hero_id}",
            pick=round(d["main_hero_appearance_rate"] * 100, 4),
            win=round(d["main_hero_win_rate"] * 100, 4),
            ban=round(d["main_hero_ban_rate"] * 100, 4),
        ))
    return heroes


def fetch_rank(client: ArenaClient, **params) -> tuple[dict, list[HeroRank]]:
    """Returns (raw response body, parsed heroes). Extra params go to the API."""
    body = client.get("/api/heroes/rank", **params)
    return body, parse_rank(body)