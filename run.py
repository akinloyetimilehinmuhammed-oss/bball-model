"""Daily run: download results + odds, refit, predict, rebuild the dashboard.

    python run.py                 # all leagues in bball/config.py
    python run.py --leagues NBA ESP LTU
    python run.py --no-odds       # skip bookmaker lines (saves API calls)
    python run.py --demo          # offline test with made-up data, no key needed
    python run.py --list-leagues Spain   # show league names the API uses
    python run.py --find-league KBL      # search every country for a league name
    python run.py --test-season 2023-2024 --leagues NBA
                                  # replay a past season (works on the free plan):
                                  # fills the Accuracy tab, no upcoming games
"""
import argparse
import sys

from bball import config, dashboard
from bball.data import normalise, parse_lines
from bball.pipeline import build


def run_live(codes, odds=True, test_season=None):
    from datetime import date, timedelta
    from bball import api
    from bball.api import ApiClient, fetch_games, fetch_odds, resolve_leagues
    client = ApiClient()
    print("Finding leagues and seasons...")
    leagues = resolve_leagues(client, codes)
    leagues = {c: dict(v) for c, v in leagues.items() if c in codes}
    today = date.today()
    state = api.load_json("state.json", {})
    last = date.fromisoformat(state["last_run"]) if state.get("last_run") else None
    stale = last is None or (today - last).days > 7
    by_lid = {}

    if test_season:
        odds = False
        leagues = {c: dict(v, season=test_season,
                           past=[api.prev_season(test_season, k) for k in range(config.PAST_SEASONS, 0, -1)])
                   for c, v in leagues.items()}
        print(f"Test mode: replaying season {test_season}")
    else:
        # One request per day: every game in the API from a couple of days ago to a week ahead.
        start = (last - timedelta(days=2)) if last and not stale else today - timedelta(days=2)
        end = today + timedelta(days=config.DAYS_AHEAD)
        print(f"Checking all games from {start} to {end}...")
        for g in api.fetch_dates(client, start, end):
            lid = (g.get("league") or {}).get("id")
            if lid:
                by_lid.setdefault(lid, []).append(g)
        if config.AUTO_DISCOVER:
            known_ids = {v["id"] for v in leagues.values()}
            added = 0
            for lid, gs in by_lid.items():
                if lid in known_ids:
                    continue
                lg, country = gs[0].get("league") or {}, gs[0].get("country") or {}
                if not any((x.get("status") or {}).get("short") == "NS" for x in gs):
                    continue  # nothing coming up
                if not api.league_wanted(lg.get("name")):
                    continue
                season = str(lg.get("season"))
                leagues[f"X{lid}"] = {
                    "id": lid, "name": lg.get("name", f"League {lid}"), "season": season,
                    "past": [api.prev_season(season, k) for k in range(config.DISCOVERED_PAST_SEASONS, 0, -1)],
                    "region": country.get("name", ""), "flag": api.flag_code(country),
                    "discovered": True, "cup": api.is_cup(lg.get("name")),
                }
                added += 1
            print(f"  found {added} more leagues and cups with upcoming games")

    games_by_code, lines_by_code = {}, {}
    n = len(leagues)
    for i, (code, info) in enumerate(leagues.items(), 1):
        print(f"Downloading {code} ({i}/{n}) {info.get('name', '')}...")
        cur_file = config.DATA_DIR / f"games_{code}_{info['season']}.json"
        full = test_season is not None or stale or not cur_file.exists()
        try:
            if not full:
                api.merge_current(code, info, by_lid.get(info["id"], []))
            raw = fetch_games(client, code, info, refresh_current=full)
        except Exception as e:
            print(f"  ! {code} games failed: {e}")
            continue
        games_by_code[code] = normalise(raw, code)

    if odds:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        soon = now + timedelta(days=config.ODDS_DAYS)
        playing = [c for c, gs in games_by_code.items()
                   if any(g["status"] == "NS" and now <= g["date"] <= soon for g in gs)]
        print(f"Downloading bookmaker lines for {len(playing)} leagues...")
        for code in playing:
            lines_by_code[code] = parse_lines(fetch_odds(client, code, leagues[code]),
                                              config.PREFERRED_BOOKMAKER)

    print("Fitting models and predicting...")
    now = None
    if test_season:
        from datetime import timedelta as td
        dates = [g["date"] for gs in games_by_code.values() for g in gs if g["season"] == test_season]
        if not dates:
            sys.exit("No games downloaded for that season. Try another season.")
        now = max(dates) + td(days=1)
    payload = build(leagues, games_by_code, lines_by_code, now=now)
    path = dashboard.write(payload)
    if not test_season:
        api.save_json("state.json", {"last_run": today.isoformat()})
    print(f"Done. {len(payload['games'])} upcoming games in {len(games_by_code)} competitions. "
          f"API calls used: {client.calls}")
    print(f"Open {path}")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--leagues", nargs="*", default=list(config.LEAGUES))
    p.add_argument("--no-odds", action="store_true")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--list-leagues", metavar="COUNTRY",
                   help='show the API\'s league names for a country, e.g. "Spain"')
    p.add_argument("--find-league", metavar="NAME",
                   help='search all leagues by name, e.g. "KBL"')
    p.add_argument("--test-season", help="replay a past season, e.g. 2023-2024")
    a = p.parse_args(argv)
    if a.list_leagues:
        from bball.api import ApiClient
        res = ApiClient().get("leagues", country=a.list_leagues).get("response", [])
        if not res:
            print("Nothing found. Country names use dashes, e.g. South-Korea, Czech-Republic.")
        for lg in res:
            print(f"  id {lg['id']:>5}  {lg['name']}")
        return
    if a.find_league:
        from bball.api import ApiClient
        res = ApiClient().get("leagues", search=a.find_league).get("response", [])
        if not res:
            print("Nothing found.")
        for lg in res:
            print(f"  id {lg['id']:>5}  {lg['name']}  ({(lg.get('country') or {}).get('name')})")
        return
    if a.demo:
        from demo import run_demo
        run_demo()
    else:
        unknown = [c for c in a.leagues if c not in config.LEAGUES]
        if unknown:
            sys.exit(f"Unknown league code(s): {unknown}. Choose from {list(config.LEAGUES)}")
        run_live(a.leagues, odds=not a.no_odds, test_season=a.test_season)


if __name__ == "__main__":
    main()
