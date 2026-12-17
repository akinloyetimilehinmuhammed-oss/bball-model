"""Settings for the basketball prediction model.

Edit LEAGUES to add or remove competitions. Each entry is matched against
API-Basketball's /leagues endpoint by country and name, so you never need
to know the numeric league IDs yourself.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "docs"          # docs/ so GitHub Pages can serve it

API_BASE = "https://v1.basketball.api-sports.io"
API_KEY = os.environ.get("APISPORTS_KEY", "")

# Seconds to wait between API calls (free plan allows ~10 per minute).
REQUEST_PAUSE = float(os.environ.get("REQUEST_PAUSE", "6.5"))

# key: short code used in the dashboard
# country / names: how to find it in the API (first name match wins).
# "country" can be one name or a list. You can also pin a league by its id:
#     "XYZ": {"id": 123, "names": [], "label": "My league"},
# If a league is not found, run:  py run.py --find-league "name"
# or:                             py run.py --list-leagues "Country"
# to see the exact names the API uses, then edit "names" (or "country") below.
LEAGUES = {
    # ---- USA
    "NBA":    {"country": "USA",       "names": ["NBA"],                                   "label": "NBA"},
    "NCAA":   {"country": "USA",       "names": ["NCAA"],                                  "label": "NCAA (men)"},
    "NCAAW":  {"country": "USA",       "names": ["NCAA Women"],                            "label": "NCAA (women)"},
    "WNBA":   {"country": "USA",       "names": ["NBA W", "WNBA"],                         "label": "WNBA"},
    # ---- European club competitions
    "EL":     {"country": "Europe",    "names": ["Euroleague"],                            "label": "EuroLeague"},
    "EC":     {"country": "Europe",    "names": ["Eurocup"],                               "label": "EuroCup"},
    "BCL":    {"country": "Europe",    "names": ["Champions League"],                      "label": "Basketball Champions League"},
    "FEC":    {"country": "Europe",    "names": ["FIBA Europe Cup", "Europe Cup"],          "label": "FIBA Europe Cup"},
    "ELW":    {"country": "Europe",    "names": ["Euroleague Women"],                      "label": "EuroLeague Women"},
    "ABA":    {"country": "Europe",    "names": ["ABA League", "ABA"],                      "label": "ABA League"},
    "BNXT":   {"country": "Europe",    "names": ["BNXT League", "BNXT"],                    "label": "BNXT (Belgium/Netherlands)"},
    # ---- European domestic leagues
    "ENG":    {"country": ["United-Kingdom", "Great-Britain", "England", "UK"], "names": ["Super League Basketball", "SLB", "BBL", "Super League"], "label": "UK SLB/BBL"},
    "FRA":    {"country": "France",    "names": ["LNB"],                                   "label": "France LNB Élite"},
    "FRA2":   {"country": "France",    "names": ["LNB Pro B", "Pro B", "Elite 2"],          "label": "France Pro B / Élite 2"},
    "ESP":    {"country": "Spain",     "names": ["ACB"],                                   "label": "Spain Liga ACB"},
    "ESP2":   {"country": "Spain",     "names": ["LEB Oro", "LEB Gold", "Primera FEB"],     "label": "Spain Primera FEB"},
    "ITA":    {"country": "Italy",     "names": ["Lega A", "Serie A"],                      "label": "Italy Lega A"},
    "LTU":    {"country": "Lithuania", "names": ["LKL"],                                   "label": "Lithuania LKL"},
    "GER":    {"country": "Germany",   "names": ["BBL"],                                   "label": "Germany BBL"},
    "TUR":    {"country": "Turkey",    "names": ["Super Ligi", "Super Lig", "BSL"],         "label": "Turkey BSL"},
    "GRE":    {"country": "Greece",    "names": ["A1", "Basket League", "GBL"],             "label": "Greece GBL"},
    "ISR":    {"country": "Israel",    "names": ["Super League", "Winner League", "Premier League"], "label": "Israel Winner League"},
    "POL":    {"country": "Poland",    "names": ["Tauron Basket Liga", "Orlen Basket Liga", "Basket Liga"], "label": "Poland PLK"},
    "CZE":    {"country": ["Czech-Republic", "Czechia", "Czech Republic"], "names": ["NBL", "Kooperativa NBL"], "label": "Czech NBL"},
    # ---- Asia / Oceania
    "AUS":    {"country": "Australia", "names": ["NBL"],                                   "label": "Australia NBL"},
    "CHN":    {"country": "China",     "names": ["CBA"],                                   "label": "China CBA"},
    "JPN":    {"country": "Japan",     "names": ["B League", "B.League", "B1"],             "label": "Japan B.League"},
    "KOR":    {"country": ["South-Korea", "Korea", "Korea-Republic"], "names": ["KBL"],   "label": "Korea KBL"},
    # PBA runs as separate conferences in the API
    "PHI1":   {"country": "Philippines", "names": ["Philippine Cup"],                      "label": "PBA Philippine Cup"},
    "PHI2":   {"country": "Philippines", "names": ["Commissioners Cup"],                   "label": "PBA Commissioners Cup"},
    "PHI3":   {"country": "Philippines", "names": ["Governors Cup"],                       "label": "PBA Governors Cup"},
    # ---- Americas
    "ARG":    {"country": "Argentina", "names": ["Liga A", "Liga Nacional", "LNB"],         "label": "Argentina Liga Nacional"},
    "BRA":    {"country": "Brazil",    "names": ["NBB"],                                   "label": "Brazil NBB"},
    "MEX":    {"country": "Mexico",    "names": ["LNBP"],                                  "label": "Mexico LNBP"},
    "PUR":    {"country": ["Puerto-Rico", "Puerto Rico"], "names": ["BSN"],               "label": "Puerto Rico BSN"},
}

# How many past seasons to keep for H2H and to stabilise ratings early in a season.
PAST_SEASONS = 2

# Days ahead to show upcoming games.
DAYS_AHEAD = 7

# Past days shown in the date strip, with predictions checked against real results.
PAST_DAYS = 7

# Model settings
HALF_LIFE_DAYS = 60       # older games count less (weight halves every 60 days)
PREV_SEASON_WEIGHT = 0.35 # extra multiplier on last season's games
RIDGE = 4.0               # shrinks team ratings toward average (bigger = more shrink)
QUARTER_RIDGE = 40.0      # much stronger shrink on a team's quarter-specific quirks
MIN_TEAM_GAMES = 6       # ignore games vs teams seen fewer times than this
# College: Division I teams play ~30 games a season, small-college visitors only a few
MIN_TEAM_GAMES_BY_LEAGUE = {"NCAA": 20, "NCAAW": 20}
H2H_SHRINK = 8.0
# (H2H_SHRINK: H2H adjustment weight = n / (n + H2H_SHRINK))
B2B_SHRINK = 40.0
# back-to-back effect above is pulled toward 0 until there is enough evidence
H2H_MAX_GAMES = 10

# Odds: preferred bookmaker name (case-insensitive substring); falls back to any.
PREFERRED_BOOKMAKER = os.environ.get("BOOKMAKER", "Bet365")

# How each league appears in the dashboard list: short name, country/region, flag code
LEAGUE_META = {
    "NBA": ("NBA", "USA", "us"), "NCAA": ("NCAA Men", "USA", "us"),
    "NCAAW": ("NCAA Women", "USA", "us"), "WNBA": ("WNBA", "USA", "us"),
    "EL": ("EuroLeague", "Europe", "eu"), "EC": ("EuroCup", "Europe", "eu"),
    "BCL": ("Champions League", "Europe", "eu"), "FEC": ("FIBA Europe Cup", "Europe", "eu"),
    "ELW": ("EuroLeague Women", "Europe", "eu"), "ABA": ("ABA League", "Adriatic", "eu"),
    "BNXT": ("BNXT League", "Belgium / Netherlands", "be"),
    "ENG": ("Super League (SLB)", "United Kingdom", "gb"),
    "FRA": ("LNB Élite", "France", "fr"), "FRA2": ("Pro B", "France", "fr"),
    "ESP": ("Liga ACB", "Spain", "es"), "ESP2": ("Primera FEB", "Spain", "es"),
    "ITA": ("Lega A", "Italy", "it"), "LTU": ("LKL", "Lithuania", "lt"),
    "GER": ("BBL", "Germany", "de"), "TUR": ("Super Lig", "Turkey", "tr"),
    "GRE": ("Basket League", "Greece", "gr"), "ISR": ("Winner League", "Israel", "il"),
    "POL": ("Basket Liga", "Poland", "pl"), "CZE": ("NBL", "Czech Republic", "cz"),
    "AUS": ("NBL", "Australia", "au"), "CHN": ("CBA", "China", "cn"),
    "JPN": ("B.League", "Japan", "jp"), "KOR": ("KBL", "South Korea", "kr"),
    "PHI1": ("PBA Philippine Cup", "Philippines", "ph"),
    "PHI2": ("PBA Commissioner's Cup", "Philippines", "ph"),
    "PHI3": ("PBA Governors' Cup", "Philippines", "ph"),
    "ARG": ("Liga A", "Argentina", "ar"), "BRA": ("NBB", "Brazil", "br"),
    "MEX": ("LNBP", "Mexico", "mx"), "PUR": ("BSN", "Puerto Rico", "pr"),
}

# ---- Automatic league discovery
# Every run, the model also looks at ALL games in the API over the coming days and
# adds any league it finds (top divisions, second divisions, cups...).
AUTO_DISCOVER = True
INCLUDE_WOMEN = True           # set True to also add women's leagues found automatically
INCLUDE_YOUTH = False          # U21, juniors, etc.
DISCOVERED_PAST_SEASONS = 1    # history downloaded for automatically found leagues
ODDS_DAYS = 3                  # fetch bookmaker lines for leagues playing in the next N days
# Words in a league name that mean "skip it" (lower case)
EXCLUDE_WORDS = ["3x3", "all-star", "all star", "friendl", "exhibition", "summer league",
                 "pre-season", "preseason", "showcase"]
WOMEN_WORDS = ["women", "woman", "female", "femen", "femin", "damen", "dames", "wcba",
               "wkbl", "wnbl", "tkbl", "dbbl", "lfb", "kbsl", "wbl1"]
YOUTH_WORDS = ["u14", "u15", "u16", "u17", "u18", "u19", "u20", "u21", "u22", "u23",
               "youth", "junior", "espoirs", "next gen", "academy"]
CUP_WORDS = ["cup", "copa", "coupe", "coppa", "pokal", "kupa", "kup", "taça", "taca",
             "cupa", "trophy", "beker", "puchar"]

# ---- betting tools
BLEND_WEIGHT = 0.4        # trust in the model vs the bookmaker line (1 = model only)
BLEND_MIN_RECORDS = 100   # real results needed per market before the weight is learned
MIN_EV = 0.03             # a pick counts as "value" when expected profit is at least 3%
PROVEN_MIN_BETS = 100     # bets needed before a market/league can be marked "proven"
LINE_MOVE_ALERT = {"FT": 3.0, "H1": 2.0, "H2": 2.0, "Q": 1.5}   # points
BETS_PER_GAME = 2         # value picks per game counted in the profit record (same as Best picks)
