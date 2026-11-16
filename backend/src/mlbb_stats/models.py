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


@dataclass(frozen=True, slots=True)
class Seed:
    seed: int
    team: str | None
    wins: int
    losses: int


@dataclass(frozen=True, slots=True)
class Match:
    match_id: str
    start_at: str | None
    local_time: str | None
    round: str | None
    best_of: int | None
    status: str | None
    team1: str | None
    team2: str | None
    score1: int | None
    score2: int | None
    winner: str | None  # team name, resolved from "team1"/"team2"
    replay_url: str | None
    week: int | None = None  # regular-season week; None for playoffs


@dataclass(frozen=True, slots=True)
class StandingRow:
    rank: int
    team: str | None
    match_point: int
    match_wins: int
    match_losses: int
    net_game_win: int
    game_wins: int
    game_losses: int

@dataclass(frozen=True, slots=True)
class HeroLink:
    hero_id: int
    other_id: int
    kind: str          # "counter" or "compat", from the endpoint it came from
    boost: float       # increase_win_rate as percentage points (meaning unverified)
    other_win: float   # percent
    other_pick: float  # percent
    rank_code: str     # the API's "bigrank" value


@dataclass(frozen=True, slots=True)
class HeroRelation:
    hero_id: int
    kind: str          # "assist", "strong" or "weak"
    target_id: int


@dataclass(frozen=True, slots=True)
class HeroTrendPoint:
    hero_id: int
    date: str
    pick: float
    win: float
    ban: float
    rank_code: str
    