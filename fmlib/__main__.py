"""Command line.

    python -m fmlib app                       (opens the app in your browser)
    python -m fmlib teams   <save folder>
    python -m fmlib parks
    python -m fmlib set-park <save folder> <team> <park number>

<save folder> is a FRAN... folder holding SAVE_000 and SAVEINFO. Close the game first.
Every write backs the folder up to <save folder>_backups first.
"""
from __future__ import annotations

import os
import sys

from .parks import BY_ID, PARKS
from .save import FranchiseSave
from .teams import DIVISIONS, Teams, park_name


def cmd_teams(folder):
    s = FranchiseSave(folder)
    print(s.label)
    for t in Teams(s.db).teams[:30]:
        print(f"{t.index:3} {t.short:<4} {t.full:<26} {DIVISIONS.get(t.division, t.division):<11} {park_name(t.park)}")


def cmd_parks():
    for p in PARKS:
        print(f"{p['id']:4}  {p['name']:<32} {p['city']:<18} {p['kind']}")


def cmd_set_park(folder, team, park):
    park = int(park)
    if park not in BY_ID:
        sys.exit(f"{park} is not a playable park number (see: python -m fmlib parks)")
    s = FranchiseSave(folder)
    teams = Teams(s.db)
    t = teams.find(team)
    backup = s.backup(os.path.normpath(folder) + "_backups")
    before = park_name(t.park)
    t = teams.set(t, park=park)
    s.write()
    print(f"{t.full}: {before} -> {park_name(t.park)}  (backup: {backup})")


def main(argv):
    if argv[:1] == ["app"]:
        from .app import run
        run("--no-browser" not in argv)
    elif len(argv) >= 2 and argv[0] == "teams":
        cmd_teams(argv[1])
    elif argv[:1] == ["parks"]:
        cmd_parks()
    elif len(argv) == 4 and argv[0] == "set-park":
        cmd_set_park(*argv[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
