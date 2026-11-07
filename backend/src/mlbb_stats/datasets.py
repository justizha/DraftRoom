from collections.abc import Callable
from dataclasses import asdict, dataclass

from .rank import parse_rank, parse_synergy


@dataclass(frozen=True)
class Dataset:
    name: str
    path: str
    grid: dict[str, list[str]]       # every filter and its allowed values
    defaults: dict[str, str]
    build: Callable[[list[dict]], dict[str, list[dict]]]  # pages -> output sections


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

DATASETS = {d.name: d for d in [HERO_RANK]}