from collections.abc import Callable
from dataclasses import asdict, dataclass

from .esports import parse_playoffs, parse_schedule, parse_standings
from .heroes import (
    parse_catalog,
    parse_hero_list,
    parse_links,
    parse_positions,
    parse_relations,
    parse_trends,
)
from .rank import parse_rank, parse_synergy

LEAGUES = ["id", "ph", "my", "kh"]
ROLES = ["tank", "fighter", "assassin", "mage", "marksman", "support"]
LANES = ["exp", "mid", "roam", "jungle", "gold"]


@dataclass(frozen=True)
class Dataset:
    name: str
    path: str                         # may hold {placeholders} filled from the grid
    grid: dict[str, list[str]]
    defaults: dict[str, str]
    build: Callable[[list[dict]], dict[str, list[dict]]]
    paginated: bool = True
    capture_only: bool = False        # save raw responses only; no parsed output
    per_hero: bool = False            # path has {hero_id}; one request per hero
    delay: float = 0.5                # seconds between per-hero requests


HERO_RANK = Dataset(
    name="hero_rank",
    path="/api/heroes/rank",
    grid={
        "days": ["1", "3", "7", "15", "30"],
        "rank": ["all", "epic", "legend", "mythic", "honor", "glory"],
    },
    defaults={"days": "7", "rank": "all"},
    build=lambda pages: {
        "heroes": [asdict(h) for h in parse_rank(pages)],
        "synergy": [asdict(e) for e in parse_synergy(pages)],
    },
)

# The hero list: names, icons, and every hero's relations, in two requests.
HEROES = Dataset(
    name="heroes",
    path="/api/heroes",
    grid={},
    defaults={},
    build=lambda pages: {
        "heroes": [asdict(h) for h in parse_hero_list(pages)],
        "relations": [asdict(r) for r in parse_relations(pages)],
    },
)

# Portrait, big portrait and splash art for every hero.
HERO_CATALOG = Dataset(
    name="hero_catalog",
    path="/api/academy/heroes/catalog",
    grid={},
    defaults={},
    build=lambda pages: {"art": [asdict(a) for a in parse_catalog(pages)]},
)

# A hero's roles and lanes are the filters it appears under; the snapshot label
# (the role or lane name) says which filter a member list belongs to.
HERO_ROLES = Dataset(
    name="hero_roles",
    path="/api/heroes/positions",
    grid={"role": ROLES},
    defaults={"role": "tank"},
    build=lambda pages: {"members": [asdict(p) for p in parse_positions(pages)]},
)

HERO_LANES = Dataset(
    name="hero_lanes",
    path="/api/heroes/positions",
    grid={"lane": LANES},
    defaults={"lane": "exp"},
    build=lambda pages: {"members": [asdict(p) for p in parse_positions(pages)]},
)


def _build_playoffs(pages: list[dict]) -> dict[str, list[dict]]:
    seeds, matches = parse_playoffs(pages)
    return {"seeds": [asdict(s) for s in seeds], "matches": [asdict(m) for m in matches]}


PLAYOFFS = Dataset(
    name="esports_playoffs",
    path="/api/esports/{league}/playoffs",
    grid={"league": LEAGUES},
    defaults={"league": "id"},
    build=_build_playoffs,
    paginated=False,
)

ESPORTS_STANDINGS = Dataset(
    name="esports_standings",
    path="/api/esports/{league}/standings",
    grid={"league": LEAGUES},
    defaults={"league": "id"},
    build=lambda pages: {"standings": [asdict(r) for r in parse_standings(pages)]},
    paginated=False,
)

ESPORTS_SCHEDULE = Dataset(
    name="esports_schedule",
    path="/api/esports/{league}/schedule",
    grid={"league": LEAGUES},
    defaults={"league": "id"},
    build=lambda pages: {"matches": [asdict(m) for m in parse_schedule(pages)]},
    paginated=False,
)


def _links_builder(kind: str) -> Callable[[list[dict]], dict[str, list[dict]]]:
    def build(pages: list[dict]) -> dict[str, list[dict]]:
        return {"links": [asdict(x) for x in parse_links(pages, kind)]}

    return build


HERO_COUNTERS = Dataset(
    name="hero_counters",
    path="/api/heroes/{hero_id}/counters",
    grid={"days": ["7"], "rank": ["all", "mythic"]},
    defaults={"days": "7", "rank": "all"},
    build=_links_builder("counter"),
    paginated=False,
    per_hero=True,
)

HERO_COMPAT = Dataset(
    name="hero_compat",
    path="/api/heroes/{hero_id}/compatibility",
    grid={"days": ["7"], "rank": ["all", "mythic"]},
    defaults={"days": "7", "rank": "all"},
    build=_links_builder("compat"),
    paginated=False,
    per_hero=True,
)

HERO_TRENDS = Dataset(
    name="hero_trends",
    path="/api/heroes/{hero_id}/trends",
    grid={"rank": ["all", "mythic"], "past-days": ["30"]},
    defaults={"rank": "all", "past-days": "30"},
    build=lambda pages: {"trends": [asdict(p) for p in parse_trends(pages)]},
    paginated=False,
    per_hero=True,
)

DATASETS = {
    d.name: d
    for d in [
        HERO_RANK,
        HEROES,
        HERO_CATALOG,
        HERO_ROLES,
        HERO_LANES,
        PLAYOFFS,
        ESPORTS_STANDINGS,
        ESPORTS_SCHEDULE,
        HERO_COUNTERS,
        HERO_COMPAT,
        HERO_TRENDS,
    ]
}