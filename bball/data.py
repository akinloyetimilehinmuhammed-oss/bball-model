"""Turn raw API records into clean game rows, and read bookmaker lines."""
import re
from datetime import datetime, timezone

FINISHED = {"FT", "AOT"}
UPCOMING = {"NS"}
PERIODS = ["Q1", "Q2", "Q3", "Q4"]
# Markets the model predicts (all are combined points of both teams).
MARKETS = ["FT", "H1", "H2", "Q1", "Q2", "Q3", "Q4"]
MARKET_LABEL = {"FT": "Full game", "H1": "1st half", "H2": "2nd half (incl. OT)",
                "Q1": "Q1", "Q2": "Q2", "Q3": "Q3", "Q4": "Q4"}


def _q(side, n):
    v = side.get(f"quarter_{n}")
    return int(v) if v is not None else None


def normalise(raw, code):
    """One dict per game. Finished games get quarter scores; others don't."""
    out = {}
    for g in raw:
        try:
            status = g["status"]["short"]
            home, away = g["teams"]["home"], g["teams"]["away"]
            when = datetime.fromisoformat(g["date"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            continue
        row = {
            "id": g["id"], "league": code,
            "season": str((g.get("league") or {}).get("season")),
            "date": when.astimezone(timezone.utc),
            "status": status,
            "home_id": home["id"], "home": home["name"],
            "away_id": away["id"], "away": away["name"],
        }
        if status in FINISHED:
            sh, sa = g["scores"]["home"], g["scores"]["away"]
            qh = [_q(sh, n) for n in range(1, 5)]
            qa = [_q(sa, n) for n in range(1, 5)]
            if None in qh or None in qa or sh.get("total") is None:
                continue
            row.update(
                hq=qh, aq=qa,
                h_total=int(sh["total"]), a_total=int(sa["total"]),
                ot=(int(sh.get("over_time") or 0) + int(sa.get("over_time") or 0)),
            )
        out[row["id"]] = row
    return list(out.values())


def actual_market_totals(g):
    """Combined points for each market of a finished game."""
    q = [g["hq"][i] + g["aq"][i] for i in range(4)]
    ft = g["h_total"] + g["a_total"]
    return {"Q1": q[0], "Q2": q[1], "Q3": q[2], "Q4": q[3],
            "H1": q[0] + q[1], "H2": ft - q[0] - q[1], "FT": ft}


# ---------------------------------------------------------------- odds

_PERIOD_PATTERNS = [
    ("Q1", r"(1st|first)\s*(qtr|quarter)|\bq1\b"),
    ("Q2", r"(2nd|second)\s*(qtr|quarter)|\bq2\b"),
    ("Q3", r"(3rd|third)\s*(qtr|quarter)|\bq3\b"),
    ("Q4", r"(4th|fourth)\s*(qtr|quarter)|\bq4\b"),
    ("H1", r"(1st|first)\s*half"),
    ("H2", r"(2nd|second)\s*half"),
]


def _market_of(bet_name):
    n = bet_name.lower()
    if "over/under" not in n and "total" not in n:
        return None
    if "home" in n or "away" in n or "team" in n or "odd/even" in n:
        return None
    for code, pat in _PERIOD_PATTERNS:
        if re.search(pat, n):
            return code
    if n.strip() in ("over/under", "total", "totals", "over/under (incl. ot)",
                     "over/under (ot included)", "total points"):
        return "FT"
    if "incl" in n or "ot" in n.split():
        return "FT"
    return None


def _main_line(values):
    """From a list of Over/Under prices, pick the line closest to even money."""
    lines = {}
    for v in values:
        m = re.match(r"\s*(over|under)\s*([0-9]+(?:\.[0-9]+)?)", str(v.get("value", "")), re.I)
        if not m:
            continue
        try:
            odd = float(v["odd"])
        except (KeyError, ValueError, TypeError):
            continue
        lines.setdefault(float(m.group(2)), {})[m.group(1).lower()] = odd
    best, gap = None, 9e9
    for line, p in lines.items():
        if "over" in p and "under" in p:
            d = abs(p["over"] - p["under"])
            if d < gap:
                best, gap = (line, p["over"], p["under"]), d
    return best


def parse_lines(raw_odds, preferred="Bet365"):
    """game_id -> {market: {"line": x, "over": odd, "under": odd, "book": name}}"""
    out = {}
    for item in raw_odds:
        gid = (item.get("game") or {}).get("id")
        books = item.get("bookmakers") or []
        if not gid or not books:
            continue
        books = sorted(books, key=lambda b: preferred.lower() not in b.get("name", "").lower())
        markets = {}
        for b in books:
            for bet in b.get("bets", []):
                mk = _market_of(bet.get("name", ""))
                if not mk or mk in markets:
                    continue
                ml = _main_line(bet.get("values", []))
                if ml:
                    markets[mk] = {"line": ml[0], "over": ml[1], "under": ml[2],
                                   "book": b.get("name", "")}
        if markets:
            out[gid] = markets
    return out
