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

    