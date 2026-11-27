from .models import Hero, HeroArt, HeroLink, HeroPosition, HeroRelation, HeroTrendPoint


def _records(pages: list[dict]):
    for body in pages:
        data = body.get("data")
        data = data if isinstance(data, dict) else {}
        for rec in data.get("records") or []:
            yield rec["data"]


def parse_hero_list(pages: list[dict]) -> list[Hero]:
    heroes: dict[int, Hero] = {}
    for d in _records(pages):
        hero_id = d["hero_id"]
        info = (d.get("hero") or {}).get("data") or {}
        heroes.setdefault(hero_id, Hero(
            id=hero_id,
            name=info.get("name") or f"Hero {hero_id}",
            head=info.get("head"),
            smallmap=info.get("smallmap"),
        ))
    return list(heroes.values())


def parse_catalog(pages: list[dict]) -> list[HeroArt]:
    """Hero images from the academy catalog. Its hero.data.name is a title
    ("Esper Assassin"), not the hero's name, so names come from the hero list."""
    art: dict[int, HeroArt] = {}
    for d in _records(pages):
        hero_id = d["hero_id"]
        art.setdefault(hero_id, HeroArt(
            hero_id=hero_id,
            head=d.get("head"),
            head_big=d.get("head_big"),
            painting=d.get("painting"),
        ))
    return list(art.values())


def parse_positions(pages: list[dict]) -> list[HeroPosition]:
    found: dict[int, HeroPosition] = {}
    for d in _records(pages):
        hero_id = d["hero_id"]
        info = (d.get("hero") or {}).get("data") or {}
        found.setdefault(hero_id, HeroPosition(
            hero_id=hero_id,
            name=info.get("name"),
            sortid=tuple(info.get("sortid") or ()),
            roadsort=tuple(info.get("roadsort") or ()),
        ))
    return list(found.values())


def parse_links(pages: list[dict], kind: str) -> list[HeroLink]:
    links = []
    for d in _records(pages):
        for sub in d.get("sub_hero") or []:
            links.append(HeroLink(
                hero_id=d["main_heroid"],
                other_id=sub["heroid"],
                kind=kind,
                boost=round(sub["increase_win_rate"] * 100, 4),
                other_win=round(sub["hero_win_rate"] * 100, 4),
                other_pick=round(sub["hero_appearance_rate"] * 100, 4),
                rank_code=str(d.get("bigrank", "")),
            ))
    return links


def parse_relations(pages: list[dict]) -> list[HeroRelation]:
    out = []
    for d in _records(pages):
        for kind, group in (d.get("relation") or {}).items():
            for target in (group or {}).get("target_hero_id") or []:
                if target:  # zeros look like empty slots
                    out.append(HeroRelation(d["hero_id"], kind, target))
    return out


def parse_trends(pages: list[dict]) -> list[HeroTrendPoint]:
    points = []
    for d in _records(pages):
        for p in d.get("win_rate") or []:
            points.append(HeroTrendPoint(
                hero_id=d["main_heroid"],
                date=p["date"],
                pick=round(p["app_rate"] * 100, 4),
                win=round(p["win_rate"] * 100, 4),
                ban=round(p["ban_rate"] * 100, 4),
                rank_code=str(d.get("bigrank", "")),
            ))
    return points