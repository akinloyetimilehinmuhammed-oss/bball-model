"""Small client for API-Basketball (api-sports.io), with on-disk caching."""
import json
import re
import time
from datetime import date, datetime, timedelta

import requests

from . import config


class ApiError(RuntimeError):
    pass


class ApiClient:
    def __init__(self, key=None):
        self.key = key or config.API_KEY
        if not self.key:
            raise ApiError("No API key. Set the APISPORTS_KEY environment variable.")
        self.calls = 0
        self._last = 0.0

    def get(self, endpoint, **params):
        wait = config.REQUEST_PAUSE - (time.time() - self._last)
        if wait > 0 and self.calls:
            time.sleep(wait)
        r = requests.get(
            f"{config.API_BASE}/{endpoint}",
            headers={"x-apisports-key": self.key},
            params=params,
            timeout=30,
        )
        self._last = time.time()
        self.calls += 1
        r.raise_for_status()
        body = r.json()
        errs = body.get("errors")
        if errs:
            raise ApiError(f"{endpoint} {params}: {errs}")
        return body

    def get_all_pages(self, endpoint, **params):
        body = self.get(endpoint, **params)
        out = list(body.get("response", []))
        paging = body.get("paging") or {}
        total = int(paging.get("total") or 1)
        for page in range(2, total + 1):
            out += self.get(endpoint, page=page, **params).get("response", [])
        return out


# ---------------------------------------------------------------- caching

def _cache_path(name):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return config.DATA_DIR / name


def load_json(name, default=None):
    p = _cache_path(name)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return default


def save_json(name, obj):
    _cache_path(name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- leagues

def _season_dates(s):
    try:
        return (datetime.fromisoformat(s["start"]).date(),
                datetime.fromisoformat(s["end"]).date())
    except Exception:
        return None, None


_SKIP = ["women", "woman", "female", "u18", "u19", "u20", "u21", "u23", "youth",
         "cup", "summer", "g league", "pre-season", "preseason", "all-star", "2"]


def _is_variant(n, w):
    """True if league name n is a women's/youth/cup version that `w` didn't ask for."""
    if n.endswith(" w") and not w.endswith(" w"):
        return True
    return any(s in n and s not in w for s in _SKIP)


def _pick_league(found, names):
    """Exact name match first, then a substring match that isn't a youth/women/cup variant."""
    for wanted in names:
        for lg in found:
            if lg.get("name", "").strip().lower() == wanted.lower():
                return lg
    for wanted in names:
        w = wanted.lower()
        for lg in found:
            n = lg.get("name", "").lower()
            if w in n and not _is_variant(n, w):
                return lg
    return None


def _countries(spec):
    c = spec.get("country") or []
    return [c] if isinstance(c, str) else list(c)


def _norm(x):
    return str(x or "").lower().replace("-", " ").replace("_", " ").strip()


def _find_league(client, spec):
    """By fixed id if given; else by country + name; else by searching the name."""
    if spec.get("id"):
        res = client.get("leagues", id=spec["id"]).get("response", [])
        return res[0] if res else None
    countries = _countries(spec)
    for c in countries:
        match = _pick_league(client.get("leagues", country=c).get("response", []), spec["names"])
        if match:
            return match
    # fall back to a name search, keeping results from the right country
    wanted_c = [_norm(c) for c in countries]
    for name in spec["names"]:
        if len(name) < 3:
            continue
        res = client.get("leagues", search=name).get("response", [])
        if wanted_c:
            res = [lg for lg in res if any(w in _norm((lg.get("country") or {}).get("name"))
                                           or _norm((lg.get("country") or {}).get("name")) in w
                                           for w in wanted_c)]
        match = _pick_league(res, [name])
        if match:
            return match
    return None


def resolve_leagues(client, codes=None, today=None):
    """Find each configured league's ID and its current + past seasons.

    Cached in data/leagues.json and only looked up again once the cached
    season has ended (or every 30 days). Delete the file to force a refresh.
    """
    today = today or date.today()
    cached = load_json("leagues.json", {})
    changed = False
    for code in (codes or config.LEAGUES):
        spec = config.LEAGUES[code]
        info = cached.get(code)
        sig = repr((spec.get("id"), spec.get("country"), spec.get("names")))
        if info and info.get("sig") != sig:
            info = None  # settings for this league changed: look it up again
        if info:
            checked = date.fromisoformat(info["checked"])
            end = date.fromisoformat(info["end"][:10]) if info.get("end") else today
            if today <= end and (today - checked).days < 30:
                continue
        match = _find_league(client, spec)
        if not match:
            print(f"  ! {code}: no league matching {spec.get('names')} in {spec.get('country')}"
                  f'  (try: py run.py --find-league "{(spec.get("names") or [code])[0]}")')
            continue
        seasons = sorted(match.get("seasons", []), key=lambda s: s.get("start") or "")
        current = None
        for s in seasons:
            a, b = _season_dates(s)
            if a and b and a <= today <= b:
                current = s
        if current is None and seasons:
            current = seasons[-1]
        idx = seasons.index(current) if current in seasons else len(seasons) - 1
        past = [s["season"] for s in seasons[max(0, idx - config.PAST_SEASONS):idx]]
        cached[code] = {
            "id": match["id"], "name": match["name"],
            "season": current["season"] if current else None,
            "past": past, "checked": today.isoformat(),
            "end": (current or {}).get("end"), "sig": sig,
        }
        changed = True
        print(f"  {code}: {match['name']} (id {match['id']}), season {cached[code]['season']}")
    if changed:
        save_json("leagues.json", cached)
    return cached


# ---------------------------------------------------------------- games + odds

def fetch_games(client, code, league, refresh_current=True):
    """Return raw game records for current + past seasons (past ones cached forever)."""
    games = []
    for season in league["past"]:
        name = f"games_{code}_{season}.json"
        data = load_json(name)
        if data is None:
            try:
                data = client.get_all_pages("games", league=league["id"], season=season)
            except ApiError as e:
                print(f"  ! {code} {season} skipped: {e}")
                continue
            save_json(name, data)
        games += data
    name = f"games_{code}_{league['season']}.json"
    data = load_json(name)
    if data is None or refresh_current:
        data = client.get_all_pages("games", league=league["id"], season=league["season"])
        save_json(name, data)
    games += data
    return games


def fetch_odds(client, code, league):
    """Return raw odds records for the current season (refreshed each run)."""
    try:
        data = client.get_all_pages("odds", league=league["id"], season=league["season"])
    except Exception as e:  # odds may not be on your plan
        print(f"  ! odds unavailable for {code}: {e}")
        return []
    save_json(f"odds_{code}.json", data)
    return data


# ---------------------------------------------------------------- discovery

def prev_season(s, k=1):
    """'2023-2024' -> '2022-2023' (k=1); '2023' -> '2022'."""
    return "-".join(str(int(x) - k) for x in str(s).split("-"))


def league_wanted(name):
    n = (name or "").lower().strip()
    if any(w in n for w in config.EXCLUDE_WORDS):
        return False
    if not config.INCLUDE_WOMEN and (n.endswith(" w") or any(w in n for w in config.WOMEN_WORDS)):
        return False
    if not config.INCLUDE_YOUTH and any(w in n for w in config.YOUTH_WORDS):
        return False
    return True


def is_cup(name):
    words = "|".join(re.escape(w) for w in config.CUP_WORDS)
    return re.search(rf"\b({words})\b", (name or "").lower()) is not None


def fetch_dates(client, start, end):
    """All games in the API from start to end (inclusive), one request per day."""
    out = []
    d = start
    while d <= end:
        try:
            out += client.get_all_pages("games", date=d.isoformat())
        except Exception as e:
            print(f"  ! games for {d} failed: {e}")
        d += timedelta(days=1)
    return out


def flag_code(country):
    code = (country or {}).get("code") or ""
    name = (country or {}).get("name") or ""
    if code:
        return code[:2].lower()
    return "eu" if name.lower() == "europe" else ""


def merge_current(code, league, extra_raw):
    """Add newly downloaded games (from the by-date requests) into the saved season file."""
    if not extra_raw:
        return
    name = f"games_{code}_{league['season']}.json"
    data = load_json(name, [])
    byid = {g["id"]: g for g in data}
    n = 0
    for g in extra_raw:
        if str((g.get("league") or {}).get("season")) == str(league["season"]):
            byid[g["id"]] = g
            n += 1
    if n:
        save_json(name, list(byid.values()))
