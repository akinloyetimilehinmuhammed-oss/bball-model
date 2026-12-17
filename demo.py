"""Offline demo: invents leagues in the same format API-Basketball returns,
then runs the real pipeline day by day so every part (H2H, odds parsing,
backtest, live tracker, dashboard) is exercised. No API key needed.
"""
import random
from datetime import datetime, timedelta, timezone

import numpy as np

from bball import config, dashboard
from bball.data import normalise, parse_lines
from bball.pipeline import build

SPECS = {  # code: (teams, points per team per game, home edge, games per team per season)
    "NBA": (30, 114, 2.5, 60),
    "ESP": (18, 82, 3.0, 26),
    "LTU": (10, 83, 3.5, 30),
    "EL":  (18, 80, 3.0, 26),
}
NAMES = {
    "NBA": "Harbor Hawks,Metro Knights,Desert Suns,Bay Breakers,River Kings,Lake Shores,Mountain Elk,Capital Eagles,Prairie Wolves,Coast Pilots,Iron Giants,Valley Vipers,Summit Bears,Delta Storm,Canyon Coyotes,Forest Owls,Island Sharks,Northern Lights,Southern Heat,Union Rails,Garden Bloom,Port Anchors,Plains Riders,Granite Rams,Neon Flyers,Bridge Builders,Copper Miners,Tide Runners,Sky Comets,Bayou Gators".split(","),
}
rng = np.random.default_rng(7)


def _names(code, n):
    if code in NAMES:
        return NAMES[code][:n]
    return [f"{code} Club {chr(65 + i)}" for i in range(n)]


def make_world(today):
    """All games for 2 seasons per league, with true scores pre-drawn."""
    world = {}
    tid = 1000
    for li, (code, (n, ppg, edge, gpt)) in enumerate(SPECS.items()):
        teams = [(tid + i, nm) for i, nm in enumerate(_names(code, n))]
        tid += 100
        q_ppg = ppg / 4
        # team strength mostly shared across quarters, small quarter quirks
        att = rng.normal(0, q_ppg / 14, (n, 1)) + rng.normal(0, q_ppg / 60, (n, 4))
        dfn = rng.normal(0, q_ppg / 14, (n, 1)) + rng.normal(0, q_ppg / 60, (n, 4))
        seasons = [("2025-2026", today - timedelta(days=430)), ("2026-2027", today - timedelta(days=70))]
        games = []
        gid = 100000 * (li + 1)
        for s_i, (season, start) in enumerate(seasons):
            # drift ratings between seasons
            att_s = att + rng.normal(0, 0.4, att.shape) * s_i
            dfn_s = dfn + rng.normal(0, 0.4, dfn.shape) * s_i
            n_games = n * gpt // 2
            days = 160
            for k in range(n_games):
                h, a = rng.choice(n, 2, replace=False)
                when = start + timedelta(days=int(k * days / n_games), hours=int(rng.integers(17, 22)))
                hq = [max(5, int(round(rng.normal(q_ppg + edge / 4 + att_s[h, q] + dfn_s[a, q], q_ppg * 0.2)))) for q in range(4)]
                aq = [max(5, int(round(rng.normal(q_ppg + att_s[a, q] + dfn_s[h, q], q_ppg * 0.2)))) for q in range(4)]
                ot_h = ot_a = 0
                while sum(hq) + ot_h == sum(aq) + ot_a:
                    ot_h += int(rng.normal(q_ppg * 0.45, 3))
                    ot_a += int(rng.normal(q_ppg * 0.45, 3))
                gid += 1
                games.append({"id": gid, "when": when, "season": season, "code": code,
                              "h": teams[h], "a": teams[a], "hq": hq, "aq": aq,
                              "ot": (ot_h, ot_a),
                              "true_total": 4 * 2 * q_ppg + edge + att_s[h].sum() + dfn_s[a].sum() + att_s[a].sum() + dfn_s[h].sum()})
        world[code] = games
    return world


def raw_games(world_games, now):
    out = []
    for g in world_games:
        done = g["when"] < now
        def side(q, ot, total):
            d = {f"quarter_{i+1}": (q[i] if done else None) for i in range(4)}
            d["over_time"] = (ot or None) if done else None
            d["total"] = total if done else None
            return d
        out.append({
            "id": g["id"], "date": g["when"].isoformat(),
            "status": {"short": ("AOT" if any(g["ot"]) else "FT") if done else "NS"},
            "league": {"season": g["season"]},
            "teams": {"home": {"id": g["h"][0], "name": g["h"][1]},
                      "away": {"id": g["a"][0], "name": g["a"][1]}},
            "scores": {"home": side(g["hq"], g["ot"][0], sum(g["hq"]) + g["ot"][0]),
                       "away": side(g["aq"], g["ot"][1], sum(g["aq"]) + g["ot"][1])},
        })
    return out


def raw_odds(world_games, now):
    """Fake bookmaker lines near the true expectation (books are good!)."""
    bet_names = {"FT": "Over/Under", "H1": "Over/Under 1st Half", "H2": "Over/Under 2nd Half",
                 "Q1": "Over/Under 1st Qtr", "Q2": "Over/Under 2nd Qtr",
                 "Q3": "Over/Under 3rd Qtr", "Q4": "Over/Under 4th Qtr"}
    share = {"FT": 1.0, "H1": 0.49, "H2": 0.51, "Q1": 0.245, "Q2": 0.245, "Q3": 0.25, "Q4": 0.26}
    out = []
    for g in world_games:
        if not (now <= g["when"] <= now + timedelta(days=config.DAYS_AHEAD)):
            continue
        # each game has its own fixed "news" error; lines get sharper near tip-off
        grng = np.random.default_rng(g["id"])
        err = grng.normal(0, 1)
        days_to = max(0.0, (g["when"] - now).total_seconds() / 86400)
        sharp = min(1.0, 0.35 + days_to / 5)
        books = []
        for bi, bname in enumerate(("Bet365", "Pinnacle", "William Hill")):
            bets = []
            for mk, name in bet_names.items():
                centre = g["true_total"] * share[mk] + err * 5.0 * share[mk] ** .5 * sharp
                centre += grng.normal(0, 0.4)
                centre = np.floor(centre) + 0.5
                vals = []
                for off in (-2, 0, 2):
                    L = centre + off
                    base = 1.9 + (0.04 if bi == 1 else 0) + grng.normal(0, 0.02)
                    po = base if off == 0 else (1.55 if off < 0 else 2.35)
                    pu = (3.75 - base) if off == 0 else (2.35 if off < 0 else 1.55)
                    vals += [{"value": f"Over {L}", "odd": f"{po:.2f}"}, {"value": f"Under {L}", "odd": f"{pu:.2f}"}]
                bets.append({"id": len(bets) + 1, "name": name, "values": vals})
            books.append({"id": 8 + bi, "name": bname, "bets": bets})
        out.append({"game": {"id": g["id"]}, "bookmakers": books})
    return out


def run_demo(days=21):
    config.DATA_DIR = config.ROOT / "demo_data"
    if config.DATA_DIR.exists():
        for f in config.DATA_DIR.glob("*.json"):
            f.unlink()
    today = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    world = make_world(today)
    leagues = {c: {"id": i, "name": config.LEAGUES[c]["label"], "season": "2026-2027", "past": ["2025-2026"]}
               for i, c in enumerate(SPECS)}
    payload = None
    for d in range(days, -1, -1):
        now = today - timedelta(days=d)
        games_by_code = {c: normalise(raw_games(w, now), c) for c, w in world.items()}
        lines_by_code = {c: parse_lines(raw_odds(w, now)) for c, w in world.items()}
        payload = build(leagues, games_by_code, lines_by_code, now=now)
    payload["demo"] = True
    path = dashboard.write(payload, config.ROOT / "docs" / "demo.html")
    print(f"Demo done: {len(payload['games'])} upcoming games -> {path}")
    return payload


if __name__ == "__main__":
    run_demo()
