"""Fit every league, predict upcoming games, track accuracy, build the payload."""
from datetime import datetime, timedelta, timezone

import numpy as np

from . import config
from .api import load_json, save_json
from .data import MARKETS, actual_market_totals
from .model import (QuarterModel, adjusted_means, backtest, build_h2h_index,
                    build_rest_index, error_sds, h2h_games, is_b2b, prob_over, win_prob)
from . import value


QUARTERS = ("Q1", "Q2", "Q3", "Q4")


def _halves_league(games):
    """True if most finished games have only two periods filled in (e.g. NCAA men).

    Such games are rewritten as [0, 1st half, 0, 2nd half] so halves add up
    correctly; quarter markets are then hidden for that league.
    """
    fin = [g for g in games if "hq" in g]
    if len(fin) < 20:
        return False
    def zero(g, i):
        return g["hq"][i] + g["aq"][i] == 0
    n = sum(1 for g in fin if (zero(g, 0) and zero(g, 2)) or (zero(g, 2) and zero(g, 3)))
    if n / len(fin) < 0.5:
        return False
    for g in fin:
        if (g["hq"][2] + g["aq"][2] == 0) and (g["hq"][3] + g["aq"][3] == 0):
            g["hq"] = [0, g["hq"][0], 0, g["hq"][1]]
            g["aq"] = [0, g["aq"][0], 0, g["aq"][1]]
    return True


def _region(code, info):
    r = info.get("region") or (getattr(config, "LEAGUE_META", {}).get(code) or ("", ""))[1]
    return str(r).lower().replace("-", " ").strip()


def _sim_params(model, home_id, away_id, mm, sds, halves):
    """Per-team, per-quarter expected points plus spread settings for the
    simulation that the dashboard runs for the extra markets."""
    hq, aq = model.quarters(home_id, away_id)
    base_margin = float(hq.sum() - aq.sum())
    shift = (mm["margin"] - base_margin) / (2 if halves else 4)
    h, a = [], []
    for k, q in enumerate(("Q1", "Q2", "Q3", "Q4")):
        if halves and k in (0, 2):
            h.append(0.0); a.append(0.0); continue
        d = float(hq[k] - aq[k]) + shift
        h.append(max(0.0, (mm[q] + d) / 2)); a.append(max(0.0, (mm[q] - d) / 2))
    P = 2 if halves else 4
    sdp = (sds["H1"] + sds["H2"]) / 2 if halves else sum(sds[q] for q in ("Q1", "Q2", "Q3", "Q4")) / 4
    sdm = sds["margin"]
    s2 = (sdp ** 2 / 2 + sdm ** 2 / (2 * P)) / 2
    rho = (sdp ** 2 / 2 - sdm ** 2 / (2 * P)) / (2 * s2)
    rho = max(-0.3, min(0.8, rho))
    # quarters are not fully independent; widen a little so full-game totals spread as in the backtest
    k = sds["FT"] / max(1e-6, (P * 2 * s2 * (1 + rho)) ** 0.5)
    s2 *= max(1.0, min(1.25, k)) ** 2
    per = [x for x in h if x > 0] or [0]
    return {"h": [_r(x, 2) for x in h], "a": [_r(x, 2) for x in a],
            "s": _r(s2 ** 0.5, 2), "r": _r(rho, 3),
            "ot": _r((sum(per) / len(per)) * (0.25 if halves else 0.45), 2)}


def _past_rec(g, code, labels, means, lines, src, halves, sds=None):
    act = actual_market_totals(g)
    rec = {"id": g["id"], "league": code, "league_label": labels.get(code, code),
           "date": g["date"].isoformat(), "home": g["home"], "away": g["away"],
           "halves": halves, "src": src,
           "pm": {k: _r(v) for k, v in means.items() if k in
                  ("FT", "H1", "H2", "Q1", "Q2", "Q3", "Q4", "home", "away", "margin")},
           "act": {**act, "hs": g["h_total"], "as": g["a_total"]}}
    if lines:
        rec["lines"] = lines
    if sds:
        rec["sd"] = sds
    return rec


def _r(x, d=1):
    return None if x is None else round(float(x), d)


def _game_brief(g, league_labels):
    q = actual_market_totals(g)
    return {"date": g["date"].strftime("%d %b %y"),
            "comp": league_labels.get(g["league"], g["league"]),
            "home": g["home"], "away": g["away"],
            "hs": g["h_total"], "as": g["a_total"],
            "total": q["FT"], "h1": q["H1"], "h2": q["H2"],
            "q": [q["Q1"], q["Q2"], q["Q3"], q["Q4"]]}


def _form(games_sorted, team_id, before, n=5):
    out = []
    for g in reversed(games_sorted):
        if g["date"] >= before:
            continue
        if team_id in (g["home_id"], g["away_id"]):
            home = g["home_id"] == team_id
            pf, pa = (g["h_total"], g["a_total"]) if home else (g["a_total"], g["h_total"])
            out.append({"date": g["date"].strftime("%d %b"),
                        "opp": g["away"] if home else g["home"],
                        "venue": "H" if home else "A",
                        "res": "W" if pf > pa else "L", "pf": pf, "pa": pa,
                        "total": pf + pa})
            if len(out) == n:
                break
    return out


# ---------------------------------------------------------------- accuracy

def _stats(records, with_lines=False):
    """records: dicts with means, sds, actual (market totals), margin_actual, lines."""
    if not records:
        return None
    res = {"games": len(records), "markets": {}}
    w_ok = [(r["means"]["margin"] > 0) == (r["margin_actual"] > 0) for r in records]
    brier = [(win_prob(r["means"]["margin"], r["sds"]["margin"]) - (r["margin_actual"] > 0)) ** 2
             for r in records]
    res["winner_pct"] = _r(100 * np.mean(w_ok))
    res["brier"] = _r(np.mean(brier), 3)
    res["spread_mae"] = _r(np.mean([abs(r["margin_actual"] - r["means"]["margin"]) for r in records]))
    for mk in MARKETS:
        recs = [r for r in records if not (mk in QUARTERS and r.get("halves"))]
        if not recs:
            continue
        errs = [r["actual"][mk] - r["means"][mk] for r in recs]
        m = {"mae": _r(np.mean(np.abs(errs))), "bias": _r(np.mean(errs))}
        if with_lines:
            picks = []
            for r in recs:
                ln = (r.get("lines") or {}).get(mk)
                if not ln or r["actual"][mk] == ln["line"]:
                    continue
                p = prob_over(r["means"][mk], r["sds"][mk], ln["line"])
                picks.append((p > 0.5) == (r["actual"][mk] > ln["line"]))
            if picks:
                m["ou_n"] = len(picks)
                m["ou_hit"] = _r(100 * np.mean(picks))
        res["markets"][mk] = m
    return res


# ---------------------------------------------------------------- main build

def build(leagues_info, games_by_code, lines_by_code, now=None):
    now = now or datetime.now(timezone.utc)
    labels = {}
    for c, inf in leagues_info.items():
        if c in config.LEAGUES:
            labels[c] = config.LEAGUES[c]["label"]
        else:
            labels[c] = f'{inf.get("region", "")} {inf.get("name", c)}'.strip()
    all_games = [g for gs in games_by_code.values() for g in gs]
    h2h_idx = build_h2h_index(all_games)
    rest_idx = build_rest_index(all_games)
    history = load_json("predictions_history.json", {})
    finished = {str(g["id"]): g for g in all_games if "hq" in g}
    # blend weights learned from real past predictions (default until 100+ per market)
    live_prev = []
    for gid, h in history.items():
        g = finished.get(gid)
        if g is not None and h.get("lines"):
            live_prev.append({"lines": h["lines"], "raw": h.get("raw") or h["means"],
                              "means": h["means"], "sds": h["sds"], "actual": actual_market_totals(g)})
    blend_w = value.fit_blend_weights(live_prev)
    weights = {k: v["w"] for k, v in blend_w.items()}
    now_iso = now.isoformat()

    out_games, out_leagues, bt_records = [], [], []
    horizon = now + timedelta(days=config.DAYS_AHEAD)

    for code, games in games_by_code.items():
        info = leagues_info.get(code)
        if not info:
            continue
        season = str(info["season"])
        halves = _halves_league(games)
        train_games = games
        if info.get("cup") and _region(code, info) not in ("", "europe", "world"):
            # Cup: few games per team, so learn from every league in that country too
            reg = _region(code, info)
            train_games = [g for c2, gs in games_by_code.items()
                           if c2 == code or _region(c2, leagues_info.get(c2) or {}) == reg
                           for g in gs]
        fin = sorted([g for g in train_games if "hq" in g], key=lambda g: g["date"])
        mtg = config.MIN_TEAM_GAMES_BY_LEAGUE.get(code)
        model = QuarterModel(fin, now, season, mtg, rest_idx)
        bt = backtest(games, h2h_idx, season, min_team_games=mtg,
                      rest_index=rest_idx) if not info.get("cup") else []
        sds = error_sds(bt, model)
        for r in bt:
            bt_records.append({"league": code, "means": r["means"], "sds": sds,
                               "actual": actual_market_totals(r["game"]),
                               "margin_actual": r["game"]["h_total"] - r["game"]["a_total"],
                               "halves": halves, "game": r["game"]})
        lg = {"code": code, "label": labels[code], "name": info.get("name"),
              "season": season, "games_used": model.n_games if model.ok else 0,
              "sd_source": sds["source"], "halves": halves,
              "sds": {k: _r(v) for k, v in sds.items() if k != "source"},
              "backtest": _stats([b for b in bt_records if b["league"] == code])}
        if model.ok:
            lg["avg_total"] = _r(model.avg.sum() * 2 + model.ot_mean)
            lg["home_edge"] = _r(model.home_edge.sum())
            lg["b2b"] = _r(model.b2b_own - model.b2b_opp)
        out_leagues.append(lg)

        lines = lines_by_code.get(code, {})
        for g in games:
            if g["status"] != "NS" or not (now <= g["date"] <= horizon):
                continue
            if not model.ok or not (model.knows(g["home_id"]) or model.knows(g["away_id"])):
                out_games.append({"id": g["id"], "league": code, "league_label": labels[code],
                                  "date": g["date"].isoformat(), "home": g["home"],
                                  "away": g["away"], "nodata": True})
                continue
            meet = h2h_games(h2h_idx, g["home_id"], g["away_id"], now)
            hb = is_b2b(rest_idx, g["home_id"], g["date"])
            ab = is_b2b(rest_idx, g["away_id"], g["date"])
            mm = adjusted_means(model, g["home_id"], g["away_id"], meet, hb, ab)
            known = model.knows(g["home_id"]) and model.knows(g["away_id"])
            prev = history.get(str(g["id"]))
            glines = {k: dict(v) for k, v in lines.get(g["id"], {}).items()}
            if not glines and prev and prev.get("lines"):
                glines = prev["lines"]          # keep the last lines we saw
            opened, alerts = value.track_lines(prev, glines, now_iso)
            raw = {k: v for k, v in mm.items() if k != "h2h_n"}
            blended = value.blend_means(raw, glines, weights)
            sds_c = {k: v for k, v in sds.items() if k != "source"}
            picks = value.value_picks(blended, sds_c, glines, halves)
            bets = value.keep_bets(prev, picks, now_iso)
            rec = {
                "id": g["id"], "league": code, "league_label": labels[code],
                "date": g["date"].isoformat(),
                "home": g["home"], "away": g["away"],
                "known": known, "halves": halves,
                "means": {k: _r(v) for k, v in blended.items()},
                "raw": {k: _r(raw[k]) for k in value.TOTALS if k in raw},
                "sds": {k: _r(v) for k, v in sds_c.items()},
                "win_home": _r(100 * win_prob(mm["margin"], sds["margin"])),
                "lines": glines,
                "picks": picks[:4],
                "alerts": alerts,
                "b2b": {"home": hb, "away": ab},
                "h2h": [_game_brief(x, labels) for x in meet],
                "h2h_adj_n": mm["h2h_n"],
                "form_home": _form(fin, g["home_id"], now),
                "form_away": _form(fin, g["away_id"], now),
                "sim": _sim_params(model, g["home_id"], g["away_id"], mm, sds, halves),
            }
            out_games.append(rec)
            history[str(g["id"])] = {
                "league": code, "date": rec["date"], "home": g["home"], "away": g["away"],
                "means": rec["means"], "raw": rec["raw"], "sds": rec["sds"],
                "lines": {k: {x: v[x] for x in ("line", "over", "under", "fair") if x in v}
                          for k, v in glines.items()},
                "open": opened, "bets": bets,
                "halves": halves,
                "made": (prev or {}).get("made", now_iso), "updated": now_iso,
            }

    # ---- live tracker: score earlier predictions whose games have finished
    live, settled = [], []
    for gid, h in history.items():
        g = finished.get(gid)
        if g is None:
            continue
        h["result"] = {"hs": g["h_total"], "as": g["a_total"]}
        settled.append({**h, "actual": actual_market_totals(g)})
        live.append({"league": h["league"], "means": h["means"], "sds": h["sds"],
                     "lines": h.get("lines") or {}, "actual": actual_market_totals(g),
                     "margin_actual": g["h_total"] - g["a_total"],
                     "halves": h.get("halves", False)})
    # drop very old unfinished entries (postponed/cancelled)
    bets_all = value.settle(settled)
    profit = value.summarise(bets_all)
    # calibration: chance of the side we picked vs how often it won
    ou_pairs = []
    for h in settled:
        for mk in value.TOTALS:
            ln = (h.get("lines") or {}).get(mk)
            if not ln or mk not in h["means"] or h["actual"].get(mk) is None or h["actual"][mk] == ln["line"]:
                continue
            po = prob_over(h["means"][mk], h["sds"][mk], ln["line"])
            over = po >= 0.5
            ou_pairs.append((po if over else 1 - po, int((h["actual"][mk] > ln["line"]) == over)))
    win_pairs = []
    for b in bt_records:
        p = win_prob(b["means"]["margin"], b["sds"]["margin"])
        fav = p >= 0.5
        win_pairs.append((p if fav else 1 - p, int((b["margin_actual"] > 0) == fav)))
    cutoff = (now - timedelta(days=30)).isoformat()
    history = {k: v for k, v in history.items() if "result" in v or v["date"] >= cutoff}
    save_json("predictions_history.json", history)

    # ---- past days: real (live) predictions where we have them, otherwise the
    # week-by-week replay, which only used results from before each game
    past_from = now - timedelta(days=config.PAST_DAYS)
    past = {}
    for b in bt_records:
        g = b["game"]
        if g["date"] >= past_from:
            past[str(g["id"])] = _past_rec(g, b["league"], labels, b["means"], {}, "replay", b["halves"])
    for gid, h in history.items():
        g = finished.get(gid)
        if g is not None and g["date"] >= past_from:
            past[gid] = _past_rec(g, h["league"], labels, h["means"], h.get("lines") or {}, "live",
                                  h.get("halves", False), h.get("sds"))
            bl = [b for b in value.settle([{**h, "actual": actual_market_totals(g)}])]
            if bl:
                past[gid]["bets"] = [{"mk": b["mk"], "side": h["bets"][b["mk"]]["side"],
                                      "line": h["bets"][b["mk"]]["line"], "odd": b["odd"],
                                      "res": b["res"], "pl": round(b["pl"], 2),
                                      "clv": None if b["clv_pct"] is None else round(100 * b["clv_pct"], 1)}
                                     for b in bl]
    past = sorted(past.values(), key=lambda r: r["date"])

    recent = sorted([h for h in history.values() if "result" in h],
                    key=lambda h: h["date"], reverse=True)[:60]
    out_games.sort(key=lambda r: r["date"])
    return {
        "generated": now.isoformat(),
        "days_ahead": config.DAYS_AHEAD,
        "meta": {**{c: {"name": inf.get("name", c), "region": str(inf.get("region", "")).replace("-", " "),
                        "flag": inf.get("flag", "")}
                    for c, inf in leagues_info.items() if inf.get("discovered")},
                 **{c: {"name": m[0], "region": m[1], "flag": m[2]}
                    for c, m in getattr(config, "LEAGUE_META", {}).items()}},
        "leagues": out_leagues,
        "games": out_games,
        "past": past,
        "past_days": config.PAST_DAYS,
        "accuracy": {
            "backtest": _stats(bt_records),
            "live": _stats(live, with_lines=True),
            "live_by_league": {c: _stats([r for r in live if r["league"] == c], True)
                               for c in {r["league"] for r in live}},
            "recent": recent,
            "profit": profit,
            "calib_ou": value.calibration(ou_pairs),
            "calib_win": value.calibration(win_pairs),
            "blend": blend_w,
        },
        "settings": {"min_ev": config.MIN_EV, "proven_n": config.PROVEN_MIN_BETS,
                     "blend_default": config.BLEND_WEIGHT},
    }
