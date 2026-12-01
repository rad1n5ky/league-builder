"""Team table (D_TEAM_PROF): names, league, division, broadcast calls and home park."""
from __future__ import annotations

from dataclasses import dataclass

from .le90 import LE90File, Table
from .parks import park_name  # noqa: F401  (re-exported)

NONE = 65535                      # "not set / use the default"
LEAGUES = {0: "AL", 1: "NL"}
DIVISIONS = {0: "AL East", 1: "AL Central", 2: "AL West", 3: "NL East", 4: "NL Central", 5: "NL West"}

@dataclass
class Team:
    index: int
    city: str
    name: str
    short: str
    league: int
    division: int
    audio_location: int
    audio_name: int
    park: int
    custom_type: int = 0
    year_edited: int = 65535

    @property
    def full(self) -> str:
        return f"{self.city} {self.name}".strip()

    def level(self) -> str:
        i = self.index
        return ("MLB" if i < 30 else "All-Star & Classic" if i < 35 else "Triple-A" if i < 65 else
                "Double-A" if i < 95 else "Single-A" if i < 125 else "College" if 135 <= i <= 153 else "Other")


class Teams:
    def __init__(self, db: LE90File):
        self.db = db
        self.table: Table = db.table("D_TEAM_PROF")
        self.teams = [self._team(i) for i in range(len(self.table.rows))]

    def _team(self, i: int) -> Team:
        r = self.table.rows[i]
        return Team(i, r["CITY_NAME"], r["TEAM_NAME"], r["SHORT_NAME"], r["LEAGUE_INX"], r["DIVISION_INX"],
                    r["AUDIO_LOCATION"], r["AUDIO_NAME"], r["STADIUM_NEXTGEN"],
                    r.get("CUSTOM_TYPE", 0), r.get("YEAR_EDITED", NONE))

    def find(self, key: str) -> Team:
        k = key.strip().lower()
        if k.isdigit() and int(k) < len(self.teams):
            return self.teams[int(k)]
        for t in self.teams[:30]:
            if k in (t.short.strip().lower(), t.name.strip().lower(), t.full.strip().lower()):
                return t
        raise KeyError(f"No MLB team called '{key}'. Use its abbreviation, nickname or slot number "
                       f"(python -m fmlib teams <save folder> lists them).")

    def set(self, team: Team, *, city=None, name=None, short=None, league=None, division=None,
            park=None, audio_location=None, audio_name=None, custom_type=None, year_edited=None) -> Team:
        t, i = self.table, team.index
        limits = {"CITY_NAME": 19, "TEAM_NAME": 19, "SHORT_NAME": 4}
        for field, v in (("CITY_NAME", city), ("TEAM_NAME", name), ("SHORT_NAME", short)):
            if v is not None:
                if len(v.encode("latin-1")) > limits[field]:
                    raise ValueError(f"{field} is limited to {limits[field]} characters")
                self.db.patch(t, i, field, v)
        for field, v in (("LEAGUE_INX", league), ("DIVISION_INX", division),
                         ("AUDIO_LOCATION", audio_location), ("AUDIO_NAME", audio_name),
                         ("CUSTOM_TYPE", custom_type), ("YEAR_EDITED", year_edited)):
            if v is not None:
                self.db.patch(t, i, field, v)
        if park is not None:
            self.db.patch(t, i, "STADIUM_LASTGEN", park)
            self.db.patch(t, i, "STADIUM_NEXTGEN", park)
        self.teams[i] = self._team(i)
        return self.teams[i]
