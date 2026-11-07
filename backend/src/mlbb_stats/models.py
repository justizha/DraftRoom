from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HeroRank:
    id: int
    name: str
    pick: float  # percent
    win: float   # percent
    ban: float   # percent