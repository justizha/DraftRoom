def make_record(hero_id, name, pick, win, ban, partners=()):
    return {
        "data": {
            "main_hero": {"data": {"head": "https://example.test/h.png", "name": name}},
            "main_hero_appearance_rate": pick,
            "main_hero_ban_rate": ban,
            "main_hero_win_rate": win,
            "main_heroid": hero_id,
            "main_hero_channel": {"id": 1},
            "sub_hero": [
                {
                    "hero": {"data": {"head": "x"}},
                    "hero_channel": {"id": 1},
                    "heroid": pid,
                    "increase_win_rate": boost,
                }
                for pid, boost in partners
            ],
        }
    }


def make_page(records, total=None):
    return {
        "code": 0,
        "message": "OK",
        "data": {"records": records, "total": len(records) if total is None else total},
        "traceID": None,
    }

def make_team(name):
    return {"name": name, "full_name": None, "logo": "https://example.test/l.png"}


def make_match(match_id, team1, team2, score1, score2, winner,
               round_="Round 1 Match 1", best_of=5, status="finished",
               start_at="2026-11-04T07:00:00+00:00"):
    return {
        "match_id": match_id, "start_at": start_at, "local_time": "14:30",
        "team1": make_team(team1), "team2": make_team(team2),
        "score1": score1, "score2": score2, "replay_url": None,
        "round": round_, "best_of": best_of, "status": status, "winner": winner,
    }


def make_playoffs(seeds, days):
    return {
        "bracket_image": "https://example.test/b.png",
        "seeds": [
            {"seed": i, "team": make_team(name), "match_wl": {"win": w, "lose": l}}
            for i, (name, w, l) in enumerate(seeds, 1)
        ],
        "days": [{"day": None, "label": label, "matches": ms} for label, ms in days],
    }

def make_links(hero_id, partners, bigrank="101", camp_type="1"):
    """partners: (other_id, boost, other_win, other_pick)"""
    return make_page([{"data": {
        "bigrank": bigrank,
        "camp_type": camp_type,
        "main_heroid": hero_id,
        "sub_hero": [
            {
                "heroid": other,
                "hero_index": i,
                "increase_win_rate": boost,
                "hero_win_rate": win,
                "hero_appearance_rate": pick,
            }
            for i, (other, boost, win, pick) in enumerate(partners, 1)
        ],
    }}])


def make_relations(hero_id, assist=(), strong=(), weak=()):
    return make_page([{"data": {
        "hero": {"data": {"name": "X"}},
        "hero_id": hero_id,
        "relation": {
            "assist": {"target_hero_id": list(assist)},
            "strong": {"target_hero_id": list(strong)},
            "weak": {"target_hero_id": list(weak)},
        },
    }}])


def make_trend(hero_id, points, bigrank="101"):
    """points: (date, pick, win, ban)"""
    return make_page([{"data": {
        "bigrank": bigrank,
        "main_heroid": hero_id,
        "win_rate": [
            {"date": d, "app_rate": pick, "win_rate": win, "ban_rate": ban}
            for d, pick, win, ban in points
        ],
    }}])