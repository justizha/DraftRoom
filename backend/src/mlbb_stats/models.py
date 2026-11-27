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


@dataclass(frozen=True, slots=True)
class TeamGame:
    match_id: str
    game: int | None
    team: str | None
    won: bool
    kills: int | None
    duration: str | None
    duration_seconds: int | None


@dataclass(frozen=True, slots=True)
class PlayerGame:
    match_id: str
    game: int | None
    team: str | None
    won: bool
    player: str | None
    hero: str | None
    hero_key: str | None      # normalised name, for joining with the hero roster
    kills: int | None
    deaths: int | None
    assists: int | None
    kda: float | None
    gold: int | None
    damage_dealt: int | None
    damage_taken: int | None
    tower_damage: int | None
    item_ids: tuple[str, ...]  # ids only: the image links are signed and expire
    emblem_id: str | None

@dataclass(frozen=True, slots=True)
class Hero:
    id: int
    name: str
    head: str | None
    smallmap: str | None


@dataclass(frozen=True, slots=True)
class HeroArt:
    hero_id: int
    head: str | None      # square portrait
    head_big: str | None  # larger portrait
    painting: str | None  # full splash art; the API has it for only a few heroes


@dataclass(frozen=True, slots=True)
class HeroPosition:
    hero_id: int
    name: str | None
    sortid: tuple    # raw codes from the API; their meaning isn't documented
    roadsort: tuple