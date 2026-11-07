from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HeroRank:
    id: int
    name: str
    pick: float  # percent
    win: float   # percent
    ban: float   # percent

@dataclass(frozen=True, slots=True)
class SynergyEdge:
    hero_id: int
    partner_id: int
    boost: float  # percentage points