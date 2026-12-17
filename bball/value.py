"""Betting-side tools: blending with the market, value (EV) picks, line movement,
profit / closing-line-value tracking and calibration.

Everything here works on totals markets (FT, H1, H2, Q1-Q4), the only markets
the API gives bookmaker lines for.
"""
import math

from . import config
from .model import prob_over

TOTALS = ("FT", "H1", "H2", "Q1", "Q2", "Q3", "Q4")


def _move_limit(mk):
    return config.LINE_MOVE_ALERT.get(mk, config.LINE_MOVE_ALERT.get("Q", 1.5))


# ------------------------------------------------------------------ blending

def blend_means(raw, lines, weights):
    """Pull the model's totals toward the bookmaker line.

    The market already knows things the model can't see (injuries, rest,
    lineups), so a mix of the two is usually more accurate than either alone.
    weights[mk] is how much to trust the model (1 = model only, 0 = book only).
    """
    out = dict(raw)
    for mk in TOTALS:
        ln = lines.get(mk)
        if ln and mk in raw:
            w = weights.get(mk, config.BLEND_WEIGHT)
            out[mk] = w * raw[mk] + (1 - w) * ln["line"]
    return out


def fit_blend_weights(live):
    """Choose the model weight per market that would have given the best
    probabilities (lowest log-loss) on real past predictions. Needs at least
    BLEND_MIN_RECORDS games per market; otherwise the default is used."""
    out = {}
    grid = [i / 20 for i in range(21)]
    for mk in TOTALS:
        rows = []
        for r in live:
            ln = (r.get("lines") or {}).get(mk)
            raw = (r.get("raw") or r["means"]).get(mk)
            act = r["actual"].get(mk)
            if not ln or raw is None or act is None or act == ln["line"]:
                continue
            rows.append((raw, ln["line"], r["sds"][mk], act > ln["line"]))
        if len(rows) < config.BLEND_MIN_RECORDS:
            out[mk] = {"w": config.BLEND_WEIGHT, "n": len(rows), "source": "default"}
            continue
        best = None
        for w in grid:
            ll = 0.0
            for raw, line, sd, over in rows:
                p = prob_over(w * raw + (1 - w) * line, sd, line)
                p = min(max(p, 1e-4), 1 - 1e-4)
                ll -= math.log(p if over else 1 - p)
            if best is None or ll < best[1]:
                best = (w, ll)
        # do not swing all the way in one go: shrink toward the default
        n = len(rows)
        w = (best[0] * n + config.BLEND_WEIGHT * config.BLEND_MIN_RECORDS) / (n + config.BLEND_MIN_RECORDS)
        out[mk] = {"w": round(w, 2), "n": n, "source": "fitted"}
    return out


# ------------------------------------------------------------------ value picks

def value_picks(means, sds, lines, halves=False):
    """Every totals market with a bookmaker price, with the model's chance and
    the expected value (EV) of a 1-unit bet on its better side at the best price."""
    out = []
    for mk in TOTALS:
        if halves and mk.startswith("Q"):
            continue
        ln = lines.get(mk)
        if not ln or not ln.get("over") or not ln.get("under") or mk not in means:
            continue
        po = prob_over(means[mk], sds[mk], ln["line"])
        ev_o = po * ln["over"] - 1
        ev_u = (1 - po) * ln["under"] - 1
        side = "over" if ev_o >= ev_u else "under"
        p = po if side == "over" else 1 - po
        fair = ln.get("fair")
        fair_side = None if fair is None else (fair if side == "over" else 1 - fair)
        out.append({"mk": mk, "side": side, "line": ln["line"],
                    "odd": ln[side], "book": ln.get("book_" + side) or ln.get("book", ""),
                    "p": round(p, 4), "fair": None if fair_side is None else round(fair_side, 4),
                    "ev": round(max(ev_o, ev_u), 4),
                    "value": max(ev_o, ev_u) >= config.MIN_EV})
    out.sort(key=lambda x: -x["ev"])
    return out


# ------------------------------------------------------------------ line movement

def track_lines(prev, lines, now_iso):
    """Keep the first line we saw (the 'open') and measure how far it has moved.
    Big moves usually mean team news (injuries, rest) the model can't see."""
    opened = dict((prev or {}).get("open") or {})
    alerts = []
    for mk, ln in lines.items():
        if mk not in opened:
            opened[mk] = {"line": ln["line"], "over": ln.get("over"), "under": ln.get("under"),
                          "fair": ln.get("fair"), "t": now_iso}
        mv = round(ln["line"] - opened[mk]["line"], 1)
        ln["open"] = opened[mk]["line"]
        ln["move"] = mv
        if abs(mv) >= _move_limit(mk):
            ln["alert"] = True
            alerts.append({"mk": mk, "from": opened[mk]["line"], "to": ln["line"], "move": mv})
    return opened, alerts


def keep_bets(prev, picks, now_iso):
    """The first time a market shows value we 'take' it at that line and price.
    Those are the bets the profit and CLV figures are calculated on."""
    bets = dict((prev or {}).get("bets") or {})
    for p in picks:
        if len(bets) >= config.BETS_PER_GAME:
            break
        if p["value"] and p["mk"] not in bets:
            bets[p["mk"]] = {"side": p["side"], "line": p["line"], "odd": p["odd"],
                             "book": p["book"], "p": p["p"], "ev": p["ev"], "t": now_iso}
    return bets


# ------------------------------------------------------------------ settling

def _result(side, line, actual):
    if actual == line:
        return 0  # push, stake back
    won = actual > line if side == "over" else actual < line
    return 1 if won else -1


def settle(history_rows):
    """history_rows: finished history entries with 'actual' (market totals),
    'bets', 'lines' (last/closing lines), 'league'. Returns profit, CLV and
    calibration summaries."""
    bets = []
    for h in history_rows:
        close = h.get("lines") or {}
        for mk, b in (h.get("bets") or {}).items():
            act = (h.get("actual") or {}).get(mk)
            if act is None:
                continue
            r = _result(b["side"], b["line"], act)
            pl = (b["odd"] - 1) if r == 1 else (-1 if r == -1 else 0)
            c = close.get(mk)
            clv_pts = clv_pct = None
            if c:
                clv_pts = (c["line"] - b["line"]) if b["side"] == "over" else (b["line"] - c["line"])
                fair = c.get("fair")
                if fair is not None and c["line"] == b["line"]:
                    fs = fair if b["side"] == "over" else 1 - fair
                    clv_pct = b["odd"] * fs - 1
                elif fair is not None:
                    # line moved: approximate the closing chance at our line
                    sd = (h.get("sds") or {}).get(mk) or 10
                    shift = (b["line"] - c["line"]) / sd
                    fo = 1 - _ncdf(_inv(1 - fair) + shift)
                    fs = fo if b["side"] == "over" else 1 - fo
                    clv_pct = b["odd"] * fs - 1
            bets.append({"league": h["league"], "mk": mk, "pl": pl, "res": r, "p": b["p"],
                         "odd": b["odd"], "clv_pts": clv_pts, "clv_pct": clv_pct,
                         "date": h.get("date", "")})
    return bets


def summarise(bets):
    def agg(rows):
        n = len(rows)
        if not n:
            return None
        staked = sum(1 for r in rows if r["res"] != 0) or 1
        pl = sum(r["pl"] for r in rows)
        wins = sum(1 for r in rows if r["res"] == 1)
        clv = [r["clv_pct"] for r in rows if r["clv_pct"] is not None]
        pts = [r["clv_pts"] for r in rows if r["clv_pts"] is not None]
        return {"n": n, "won": wins, "pl": round(pl, 2), "roi": round(100 * pl / staked, 1),
                "hit": round(100 * wins / staked, 1),
                "clv": None if not clv else round(100 * sum(clv) / len(clv), 1),
                "clv_beat": None if not clv else round(100 * sum(1 for c in clv if c > 0) / len(clv)),
                "clv_pts": None if not pts else round(sum(pts) / len(pts), 2),
                "proven": n >= config.PROVEN_MIN_BETS and pl > 0}
    by_mk = {mk: agg([b for b in bets if b["mk"] == mk]) for mk in TOTALS}
    leagues = sorted({b["league"] for b in bets})
    by_lg = {c: agg([b for b in bets if b["league"] == c]) for c in leagues}
    return {"all": agg(bets),
            "by_market": {k: v for k, v in by_mk.items() if v},
            "by_league": {k: v for k, v in by_lg.items() if v}}


def calibration(pairs, edges=(0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.01)):
    """pairs: (predicted chance, happened 0/1). Groups by chance and compares
    with how often it actually happened. A well calibrated model's 60% picks
    win about 60% of the time."""
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        g = [y for p, y in pairs if lo <= p < hi]
        if g:
            ps = [p for p, y in pairs if lo <= p < hi]
            out.append({"bin": f"{round(lo*100)}–{min(100, round(hi*100))}%", "n": len(g),
                        "pred": round(100 * sum(ps) / len(ps), 1),
                        "hit": round(100 * sum(g) / len(g), 1)})
    return out


# ------------------------------------------------------------------ maths

def _ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _inv(p):
    """Inverse standard normal CDF (Acklam's approximation)."""
    p = min(max(p, 1e-9), 1 - 1e-9)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549671010139730e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - 0.02425:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
