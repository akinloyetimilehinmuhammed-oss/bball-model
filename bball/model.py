"""Quarter-by-quarter team rating model.

For every league and every quarter, each team gets an attack rating (points
it scores above average) and a defence rating (points it allows above
average), plus a league average and a home-court edge for that quarter:

    home points in Qk = avg_k + home_edge_k + attack[home]_k + defence[away]_k
    away points in Qk = avg_k               + attack[away]_k + defence[home]_k

Ratings are fitted by weighted ridge regression: recent games count more,
last season counts less, and ratings are pulled toward zero so teams with
few games are not over-trusted. Adding up the quarters gives halves and the
full game; the spread is home points minus away points.

Uncertainty (how far results scatter around a prediction) is measured by a
walk-forward backtest: the model is refitted every week of the season using
only games played before then, and its errors on the next week's games are
recorded. Those honest errors set the standard deviations used for the win
and over/under probabilities, and also feed the accuracy page.
"""
import math
from datetime import timedelta

import numpy as np

from . import config
from .data import MARKETS, actual_market_totals


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class QuarterModel:
    def __init__(self, games, as_of, current_season, min_team_games=None, rest_index=None):
        """games: finished game rows (any seasons). Only games before as_of are used."""
        train = [g for g in games if "hq" in g and g["date"] < as_of]
        # Drop games against teams that hardly appear (e.g. NCAA non-Division I
        # opponents). Left in, they get rated as "average" and that distorts
        # everyone else's ratings and the home edge.
        seen = {}
        for g in train:
            seen[g["home_id"]] = seen.get(g["home_id"], 0) + 1
            seen[g["away_id"]] = seen.get(g["away_id"], 0) + 1
        mtg = min_team_games or config.MIN_TEAM_GAMES
        train = [g for g in train if seen[g["home_id"]] >= mtg and seen[g["away_id"]] >= mtg]
        self.n_games = len(train)
        teams = sorted({g["home_id"] for g in train} | {g["away_id"] for g in train})
        self.idx = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        self.ok = self.n_games >= 10 and n >= 2
        if not self.ok:
            return

        # weights: exponential time decay, plus down-weight for past seasons
        age = np.array([(as_of - g["date"]).total_seconds() / 86400 for g in train])
        w = 0.5 ** (age / config.HALF_LIFE_DAYS)
        w *= np.array([1.0 if g["season"] == current_season else config.PREV_SEASON_WEIGHT
                       for g in train])
        w = np.maximum(w, 0.02)

        # parameters: [avg, home_edge, attack(n), defence(n)]
        P = 2 + 2 * n
        A = np.zeros((P, P))
        B = np.zeros((P, 4))
        hi = np.array([self.idx[g["home_id"]] for g in train])
        ai = np.array([self.idx[g["away_id"]] for g in train])
        yh = np.array([g["hq"] for g in train], dtype=float)  # (G, 4)
        ya = np.array([g["aq"] for g in train], dtype=float)

        def add_rows(cols, weights, y):
            # each row has value 1 in each of `cols`
            for c1 in cols:
                for c2 in cols:
                    np.add.at(A, (c1, c2), weights)
                np.add.at(B, c1, weights[:, None] * y)

        zeros = np.zeros_like(hi)
        # home rows: avg, home_edge, attack[home], defence[away]
        add_rows([zeros, zeros + 1, 2 + hi, 2 + n + ai], w, yh)
        # away rows: avg, attack[away], defence[home]
        add_rows([zeros, 2 + ai, 2 + n + hi], w, ya)

        # Stage 1: full-game team ratings (sum of the four quarters).
        reg = np.full(P, config.RIDGE)
        reg[:2] = 1e-6
        b_tot = np.linalg.solve(A + np.diag(reg), B.sum(axis=1))
        # Stage 2: quarter-specific quirks (e.g. slow starters), shrunk much
        # harder, because most quarter-to-quarter differences are just noise.
        # Target = quarter points minus that quarter's share of the full-game fit.
        share = B[0] / B[0].sum()
        resid_B = B - np.outer(A @ b_tot, share)
        reg_q = np.full(P, config.QUARTER_RIDGE)
        reg_q[:2] = 1e-6
        beta = np.outer(b_tot, share) + np.linalg.solve(A + np.diag(reg_q), resid_B)  # (P, 4)
        self.avg = beta[0]
        self.home_edge = beta[1]
        self.att = beta[2:2 + n]
        self.dfn = beta[2 + n:]

        tw = w.sum()
        self.ot_mean = float(sum(wi * g["ot"] for wi, g in zip(w, train)) / tw)

        # Fatigue: how much a team on the second night of a back-to-back scores
        # (own) and lets in (opp) compared with the model's expectation.
        self.b2b_own = self.b2b_opp = 0.0
        if rest_index is not None:
            so = no = sp = np_ = 0.0
            for wi, g, h_i, a_i in zip(w, train, hi, ai):
                hb = is_b2b(rest_index, g["home_id"], g["date"])
                ab = is_b2b(rest_index, g["away_id"], g["date"])
                if not (hb or ab):
                    continue
                ph, pa = self.quarters(g["home_id"], g["away_id"])
                rh = sum(g["hq"]) - float(ph.sum())
                ra = sum(g["aq"]) - float(pa.sum())
                if hb:
                    so += wi * rh; no += wi; sp += wi * ra; np_ += wi
                if ab:
                    so += wi * ra; no += wi; sp += wi * rh; np_ += wi
            k = config.B2B_SHRINK
            self.b2b_own = so / (no + k)
            self.b2b_opp = sp / (np_ + k)

    def knows(self, team_id):
        return self.ok and team_id in self.idx

    def quarters(self, home_id, away_id, neutral=False, hb=False, ab=False):
        """Expected points per quarter: (home[4], away[4]). hb/ab: team on a back-to-back."""
        h = self.idx.get(home_id)
        a = self.idx.get(away_id)
        ha = self.att[h] if h is not None else 0.0
        hd = self.dfn[h] if h is not None else 0.0
        aa = self.att[a] if a is not None else 0.0
        ad = self.dfn[a] if a is not None else 0.0
        edge = 0.0 if neutral else self.home_edge
        hq = self.avg + edge + ha + ad
        aq = self.avg + aa + hd
        if hb or ab:
            share = self.avg / self.avg.sum() if self.avg.sum() else np.full(4, 0.25)
            hq = hq + share * (self.b2b_own * hb + self.b2b_opp * ab)
            aq = aq + share * (self.b2b_own * ab + self.b2b_opp * hb)
        return hq, aq

    def market_means(self, home_id, away_id, hb=False, ab=False):
        hq, aq = self.quarters(home_id, away_id, hb=hb, ab=ab)
        q = hq + aq
        return {
            "Q1": q[0], "Q2": q[1], "Q3": q[2], "Q4": q[3],
            "H1": q[0] + q[1], "H2": q[2] + q[3] + self.ot_mean,
            "FT": q.sum() + self.ot_mean,
            "home": hq.sum() + self.ot_mean / 2, "away": aq.sum() + self.ot_mean / 2,
            "margin": hq.sum() - aq.sum(),
        }


# ---------------------------------------------------------------- H2H

def build_rest_index(all_games):
    """team id -> sorted dates of all its games (any competition, played or not)."""
    idx = {}
    for g in all_games:
        idx.setdefault(g["home_id"], []).append(g["date"])
        idx.setdefault(g["away_id"], []).append(g["date"])
    for v in idx.values():
        v.sort()
    return idx


def is_b2b(rest_index, team_id, when):
    """True if the team also played within the previous ~36 hours."""
    if not rest_index:
        return False
    import bisect
    dates = rest_index.get(team_id) or []
    i = bisect.bisect_left(dates, when - timedelta(hours=2))
    if i == 0:
        return False
    return (when - dates[i - 1]) <= timedelta(hours=36)


def build_h2h_index(all_games):
    """Pair of team ids -> their finished meetings, newest first (all competitions)."""
    idx = {}
    for g in all_games:
        if "hq" in g:
            idx.setdefault(frozenset((g["home_id"], g["away_id"])), []).append(g)
    for v in idx.values():
        v.sort(key=lambda g: g["date"], reverse=True)
    return idx


def h2h_games(h2h_index, a, b, before, limit=config.H2H_MAX_GAMES):
    """Last meetings between teams a and b before a given time."""
    return [g for g in h2h_index.get(frozenset((a, b)), []) if g["date"] < before][:limit]


def h2h_adjustment(model, meetings, home_id):
    """How much the two teams have beaten the model's expectation when they meet.

    Returns (total_adj, margin_adj from home_id's view, n_used), shrunk toward 0.
    """
    res_t, res_m = [], []
    for g in meetings:
        if not (model.knows(g["home_id"]) and model.knows(g["away_id"])):
            continue
        mm = model.market_means(g["home_id"], g["away_id"])
        res_t.append(g["h_total"] + g["a_total"] - mm["FT"])
        rm = (g["h_total"] - g["a_total"]) - mm["margin"]
        res_m.append(rm if g["home_id"] == home_id else -rm)
    n = len(res_t)
    if n == 0:
        return 0.0, 0.0, 0
    k = n / (n + config.H2H_SHRINK)
    return k * float(np.mean(res_t)), k * float(np.mean(res_m)), n


def adjusted_means(model, home_id, away_id, meetings, hb=False, ab=False):
    mm = model.market_means(home_id, away_id, hb=hb, ab=ab)
    t_adj, m_adj, n = h2h_adjustment(model, meetings, home_id)
    if n:
        reg = sum(mm[q] for q in ("Q1", "Q2", "Q3", "Q4"))
        for q in ("Q1", "Q2", "Q3", "Q4"):
            mm[q] += t_adj * mm[q] / reg
        mm["H1"] = mm["Q1"] + mm["Q2"]
        mm["H2"] = mm["Q3"] + mm["Q4"] + model.ot_mean
        mm["FT"] += t_adj
        mm["margin"] += m_adj
        mm["home"] = (mm["FT"] + mm["margin"]) / 2
        mm["away"] = (mm["FT"] - mm["margin"]) / 2
    mm["h2h_n"] = n
    return mm


# ---------------------------------------------------------------- backtest

def backtest(games, h2h_index, current_season, step_days=7, min_games=40, min_team_games=None,
             rest_index=None):
    """Walk-forward test over the current season.

    Returns a list of records {game, means} predicted with only prior data.
    """
    fin = sorted([g for g in games if "hq" in g], key=lambda g: g["date"])
    cur = [g for g in fin if g["season"] == current_season]
    if not cur:
        return []
    start = cur[0]["date"]
    # need some current-season games before the first test window
    before_cur = [g for g in fin if g["date"] < start]
    if len(before_cur) < min_games and len(cur) > min_games:
        start = cur[min(min_games, len(cur) - 1)]["date"]
    out = []
    t = start
    end = cur[-1]["date"] + timedelta(seconds=1)
    while t < end:
        t2 = t + timedelta(days=step_days)
        window = [g for g in cur if t <= g["date"] < t2]
        if window:
            m = QuarterModel(fin, t, current_season, min_team_games, rest_index)
            if m.ok:
                for g in window:
                    if m.knows(g["home_id"]) and m.knows(g["away_id"]):
                        meet = h2h_games(h2h_index, g["home_id"], g["away_id"], g["date"])
                        out.append({"game": g, "means": adjusted_means(
                            m, g["home_id"], g["away_id"], meet,
                            is_b2b(rest_index, g["home_id"], g["date"]),
                            is_b2b(rest_index, g["away_id"], g["date"]))})
        t = t2
    return out


def error_sds(records, fallback_model=None):
    """Standard deviation of prediction errors for each market and the margin."""
    sds = {}
    if len(records) >= 30:
        for mk in MARKETS:
            errs = [actual_market_totals(r["game"])[mk] - r["means"][mk] for r in records]
            sds[mk] = float(np.std(errs, ddof=1))
        merr = [(r["game"]["h_total"] - r["game"]["a_total"]) - r["means"]["margin"] for r in records]
        sds["margin"] = float(np.std(merr, ddof=1))
        sds["source"] = f"backtest ({len(records)} games)"
        return sds
    # Not enough history yet: typical basketball values, scaled to scoring level.
    scale = 1.0
    if fallback_model is not None and fallback_model.ok:
        scale = math.sqrt(max(fallback_model.avg.sum() * 2, 100) / 220.0)
    base = {"FT": 17.5, "H1": 11.5, "H2": 12.5, "Q1": 7.5, "Q2": 7.5, "Q3": 7.5, "Q4": 8.0,
            "margin": 13.0}
    sds = {k: v * scale for k, v in base.items()}
    sds["source"] = "default (too few games for backtest)"
    return sds


def prob_over(mean, sd, line):
    return 1.0 - norm_cdf((line - mean) / sd)


def win_prob(margin, sd):
    return norm_cdf(margin / sd)
