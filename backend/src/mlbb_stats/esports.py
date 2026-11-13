from .models import Match, Seed, StandingRow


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