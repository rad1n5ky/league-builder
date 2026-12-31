"""The state outline shown next to a team's name (team select wheel and elsewhere): NSW/UI/ART/TEXTURES/
TEAMBRANDING_2.TEX holds one icon per state (stateicon_tx ...), 19 of them, and the game picks one by league position
(slot), not by team. Several positions share an icon (five use California's), so once teams move, some would always
show another team's state; and most minor-league clubs' states have no icon. So when teams move, the icons are all
blanked. plan() (what each icon could show) is kept for a possible future option."""
from __future__ import annotations

import os

from .builds import at
from . import gamefiles
from .logos import LOGO_DIR, Pack

FILE = "TEAMBRANDING_2.TEX"
REL = (*LOGO_DIR, FILE)

# the icon each league position (MLB slot) shows: the stock team's state
SLOT_STATE = ["md", "ma", "ny", "fl", "on", "il", "oh", "mi", "mo", "mn", "tx", "ca", "ca", "wa", "tx",
              "ga", "fl", "ny", "pa", "dc", "il", "oh", "wi", "pa", "mo", "az", "co", "ca", "ca", "ca"]

# home state (or province) of minor-league clubs, by the city name in the stock roster files
CITY_STATE = {
    "Buffalo": "ny", "Charlotte": "nc", "Durham": "nc", "Jacksonville": "fl", "Lehigh Valley": "pa", "Norfolk": "va",
    "Rochester": "ny", "Scranton/WB": "pa", "Syracuse": "ny", "Worcester": "ma", "Gwinnett": "ga",
    "Indianapolis": "in", "Iowa": "ia", "Louisville": "ky", "Memphis": "tn", "Nashville": "tn", "Omaha": "ne",
    "St. Paul": "mn", "Toledo": "oh", "Albuquerque": "nm", "El Paso": "tx", "Oklahoma City": "ok",
    "Round Rock": "tx", "Sugar Land": "tx", "Las Vegas": "nv", "Reno": "nv", "Sacramento": "ca", "Salt Lake": "ut",
    "Tacoma": "wa", "Binghamton": "ny", "Hartford": "ct", "New Hampshire": "nh", "Portland": "me", "Reading": "pa",
    "Somerset": "nj", "Akron": "oh", "Altoona": "pa", "Chesapeake": "md", "Erie": "pa", "Harrisburg": "pa",
    "Richmond": "va", "Birmingham": "al", "Chattanooga": "tn", "Rocket City": "al", "Knoxville": "tn",
    "Biloxi": "ms", "Montgomery": "al", "Pensacola": "fl", "Arkansas": "ar", "NW Arkansas": "ar",
    "Springfield": "mo", "Tulsa": "ok", "Wichita": "ks", "Amarillo": "tx", "Corpus Christi": "tx", "Frisco": "tx",
    "Midland": "tx", "San Antonio": "tx", "Dayton": "oh", "Fort Wayne": "in", "Great Lakes": "mi",
    "Lake County": "oh", "Lansing": "mi", "West Michigan": "mi", "Beloit": "wi", "Cedar Rapids": "ia",
    "Peoria": "il", "Quad Cities": "ia", "South Bend": "in", "Wisconsin": "wi", "Frederick": "md",
    "Brooklyn": "ny", "Hudson Valley": "ny", "Jersey Shore": "nj", "Wilmington": "de", "Asheville": "nc",
    "Bowling Green": "ky", "Greensboro": "nc", "Greenville": "sc", "Hub City": "sc", "Rome": "ga",
    "Winston-Salem": "nc", "Eugene": "or", "Everett": "wa", "Hillsboro": "or", "Spokane": "wa",
    "Tri-City": "wa", "Vancouver": "bc"}
MLB_CITY_STATE = {
    "Baltimore": "md", "Boston": "ma", "New York": "ny", "Tampa Bay": "fl", "Tampa": "fl", "Toronto": "on",
    "Chicago": "il", "Cleveland": "oh", "Detroit": "mi", "Kansas City": "mo", "Minnesota": "mn", "Houston": "tx",
    "Los Angeles": "ca", "Anaheim": "ca", "Oakland": "ca", "San Jose": "ca", "Seattle": "wa", "Texas": "tx",
    "Dallas": "tx", "Atlanta": "ga", "Miami": "fl", "Florida": "fl", "Philadelphia": "pa", "Washington": "dc",
    "Cincinnati": "oh", "Milwaukee": "wi", "Pittsburgh": "pa", "St. Louis": "mo", "Arizona": "az", "Phoenix": "az",
    "Colorado": "co", "Denver": "co", "San Diego": "ca", "San Francisco": "ca", "Montreal": "qc"}


def slot_states(romfs: str) -> list[str | None]:
    """Home state of the team in each major-league slot now, from the city name in the roster files (so renames
    count; Columbus is the Ohio one). The Athletics' stock city is blank: California."""
    from .le90 import LE90File
    prof = LE90File(open(at(romfs, "FRONTEND", "STATS", "ROSTERS.BIN"), "rb").read()).table("D_TEAM_PROF")
    out = []
    for slot in range(30):
        r = prof.rows[slot]
        city = str(r.get("CITY_NAME", "")).strip()
        if not city:
            out.append("ca" if str(r.get("TEAM_NAME", "")).strip() == "Athletics" else None)
        elif city == "Columbus":
            out.append("oh")
        else:
            out.append(MLB_CITY_STATE.get(city) or CITY_STATE.get(city))
    return out


def plan(states: list[str | None], have: set[str]) -> dict[str, str | None]:
    """Icon -> the icon to copy into it (None: blank). Icons that stay as they are aren't listed.
    An icon can only show one state for every position that uses it, so: if any team using it is from its own state,
    it stays; otherwise it shows the state (that the game has an icon for) most of its teams are from, the first such
    team in slot order winning a tie; blank if none of its teams' states has an icon."""
    users: dict[str, list[str | None]] = {}
    for slot, icon in enumerate(SLOT_STATE):
        users.setdefault(icon, []).append(states[slot])
    out = {}
    for icon, sts in users.items():
        if icon in sts:
            continue
        cands = [st for st in sts if st in have]
        out[icon] = max(cands, key=lambda st: (cands.count(st), -cands.index(st))) if cands else None
    return out


def update(romfs: str, steps: list[dict] | None = None) -> list[str]:
    """Teams moving between league positions makes the state icons wrong (they're tied to the position), so once
    teams move, every state icon is blanked. Returns the icons blanked."""
    from . import texwrite
    path = at(romfs, *REL)
    if not os.path.exists(path):
        return []
    stock = os.path.join(gamefiles.originals_root(romfs), *REL)
    gamefiles.backup(romfs, [REL])
    p = Pack(stock if os.path.exists(stock) else path)
    done = []
    for name in sorted(p.entries):
        if name.startswith("stateicon_"):
            texwrite.blank(p, name)
            done.append(name)
    p.save(path)
    return done
