import re

from .models import Match, PlayerGame, Seed, StandingRow, TeamGame


def _data(body: dict) -> dict:
    """Accept both {code, data: {...}} and an unwrapped body."""
    inner = body.get("data")
    return inner if isinstance(inner, dict) else body


def _team_name(team: dict | None) -> str | None:
    return (team or {}).get("name")


def _parse_match(m: dict, week: int | None = None) -> Match:
    team1 = _team_name(m.get("team1"))
    team2 = _team_name(m.get("team2"))
    return Match(
        match_id=str(m["match_id"]),
        start_at=m.get("start_at"),
        local_time=m.get("local_time"),
        round=m.get("round"),
        best_of=m.get("best_of"),
        status=m.get("status"),
        team1=team1,
        team2=team2,
        score1=m.get("score1"),
        score2=m.get("score2"),
        winner={"team1": team1, "team2": team2}.get(m.get("winner")),
        replay_url=m.get("replay_url"),
        week=week,
    )


def parse_playoffs(pages: list[dict]) -> tuple[list[Seed], list[Match]]:
    seeds: list[Seed] = []
    matches: list[Match] = []
    for body in pages:
        data = _data(body)
        for s in data.get("seeds") or []:
            wl = s.get("match_wl") or {}
            seeds.append(Seed(
                seed=s["seed"],
                team=_team_name(s.get("team")),
                wins=wl.get("win", 0),
                losses=wl.get("lose", 0),
            ))
        for day in data.get("days") or []:
            for m in day.get("matches") or []:
                matches.append(_parse_match(m))
    return seeds, matches


def parse_schedule(pages: list[dict]) -> list[Match]:
    matches: list[Match] = []
    for body in pages:
        for week in _data(body).get("weeks") or []:
            for day in week.get("days") or []:
                for m in day.get("matches") or []:
                    matches.append(_parse_match(m, week.get("week")))
    return matches


def parse_standings(pages: list[dict]) -> list[StandingRow]:
    rows: list[StandingRow] = []
    for body in pages:
        for r in _data(body).get("standings") or []:
            match_wl = r.get("match_wl") or {}
            game_wl = r.get("game_wl") or {}
            rows.append(StandingRow(
                rank=r["rank"],
                team=_team_name(r.get("team")),
                match_point=r.get("match_point", 0),
                match_wins=match_wl.get("win", 0),
                match_losses=match_wl.get("lose", 0),
                net_game_win=r.get("net_game_win", 0),
                game_wins=game_wl.get("win", 0),
                game_losses=game_wl.get("lose", 0),
            ))
    return rows

def hero_key(name: str | None) -> str | None:
    """Normalise names so "Chang'e" and "change" both become "change"."""
    if not name:
        return None
    return re.sub(r"[^a-z0-9]", "", name.lower()) or None


def duration_seconds(text: str | None) -> int | None:
    if not text:
        return None
    try:
        parts = [int(p) for p in text.split(":")]
    except ValueError:
        return None
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def parse_match_details(bodies: list[dict]) -> tuple[list[TeamGame], list[PlayerGame]]:
    team_games: list[TeamGame] = []
    player_games: list[PlayerGame] = []
    for body in bodies:
        match_id = str(body.get("match_id", ""))
        for game in body.get("games") or []:
            number = game.get("number")
            duration = game.get("duration")
            for team in game.get("teams") or []:
                name = _team_name(team.get("team"))
                won = bool(team.get("winner"))
                team_games.append(TeamGame(
                    match_id=match_id,
                    game=number,
                    team=name,
                    won=won,
                    kills=team.get("kills"),
                    duration=duration,
                    duration_seconds=duration_seconds(duration),
                ))
                for p in team.get("players") or []:
                    hero = (p.get("hero") or {}).get("name")
                    player_games.append(PlayerGame(
                        match_id=match_id,
                        game=number,
                        team=name,
                        won=won,
                        player=p.get("name"),
                        hero=hero,
                        hero_key=hero_key(hero),
                        kills=p.get("kills"),
                        deaths=p.get("deaths"),
                        assists=p.get("assists"),
                        kda=p.get("kda"),
                        gold=p.get("gold"),
                        damage_dealt=p.get("damage_dealt"),
                        damage_taken=p.get("damage_taken"),
                        tower_damage=p.get("tower_damage"),
                        item_ids=tuple(
                            str(i["id"]) for i in p.get("items") or [] if i.get("id") is not None
                        ),
                        emblem_id=(p.get("emblem") or {}).get("id"),
                    ))
    return team_games, player_games