from .models import HeroLink, HeroRelation, HeroTrendPoint


def _records(pages: list[dict]):
    for body in pages:
        data = body.get("data")
        data = data if isinstance(data, dict) else {}
        for rec in data.get("records") or []:
            yield rec["data"]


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