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


def _all_lines(values):
    lines = {}
    for v in values:
        m = re.match(r"\s*(over|under)\s*([0-9]+(?:\.[0-9]+)?)", str(v.get("value", "")), re.I)
        if not m:
            continue
        try:
            odd = float(v["odd"])
        except (KeyError, ValueError, TypeError):
            continue
        if odd <= 1.0:
            continue
        lines.setdefault(float(m.group(2)), {})[m.group(1).lower()] = odd
    return {k: v for k, v in lines.items() if "over" in v and "under" in v}


def parse_lines(raw_odds, preferred="Bet365"):
    """game_id -> {market: {...}} using every bookmaker the API returns.

    line      the consensus main line (the one most bookmakers have as their main line)
    over/under  the BEST price available for each side at that line
    book_over / book_under  which bookmaker offers that best price
    fair      chance of Over implied by the bookmakers, margin removed, averaged
    nbooks    how many bookmakers offer that line
    """
    out = {}
    for item in raw_odds:
        gid = (item.get("game") or {}).get("id")
        books = item.get("bookmakers") or []
        if not gid or not books:
            continue
        per_mk = {}
        for b in books:
            seen = set()
            for bet in b.get("bets", []):
                mk = _market_of(bet.get("name", ""))
                if not mk or mk in seen:
                    continue
                lines = _all_lines(bet.get("values", []))
                if not lines:
                    continue
                seen.add(mk)
                main = min(lines, key=lambda L: abs(lines[L]["over"] - lines[L]["under"]))
                per_mk.setdefault(mk, []).append((b.get("name", ""), main, lines))
        markets = {}
        for mk, entries in per_mk.items():
            mains = [e[1] for e in entries]
            counts = {}
            for L in mains:
                counts[L] = counts.get(L, 0) + 1
            med = sorted(mains)[len(mains) // 2]
            line = max(counts, key=lambda L: (counts[L], -abs(L - med),
                                              any(preferred.lower() in e[0].lower() and e[1] == L
                                                  for e in entries)))
            offers = [(e[0], e[2][line]) for e in entries if line in e[2]]
            if not offers:
                continue
            bo = max(offers, key=lambda o: o[1]["over"])
            bu = max(offers, key=lambda o: o[1]["under"])
            fairs = [(1 / o["over"]) / (1 / o["over"] + 1 / o["under"]) for _, o in offers]
            markets[mk] = {"line": line, "over": round(bo[1]["over"], 3), "under": round(bu[1]["under"], 3),
                           "book_over": bo[0], "book_under": bu[0], "book": bo[0],
                           "fair": round(sum(fairs) / len(fairs), 4), "nbooks": len(offers)}
        if markets:
            out[gid] = markets
    return out
