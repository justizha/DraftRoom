from collections.abc import Callable
from dataclasses import asdict, dataclass

from .esports import parse_playoffs, parse_schedule, parse_standings
from .rank import parse_rank, parse_synergy

LEAGUES = ["id", "ph", "my", "kh"]


@dataclass(frozen=True)
class Dataset:
    name: str
    path: str                         # may hold {placeholders} filled from the grid
    grid: dict[str, list[str]]
    defaults: dict[str, str]
    build: Callable[[list[dict]], dict[str, list[dict]]]
    paginated: bool = True
    capture_only: bool = False        # save raw responses only; no parsed output yet


def _nothing(pages: list[dict]) -> dict[str, list[dict]]:
    return {}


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

DATASETS = {
    d.name: d for d in [HERO_RANK, PLAYOFFS, ESPORTS_STANDINGS, ESPORTS_SCHEDULE]
}