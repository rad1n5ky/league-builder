"""The game's own roster files (FRONTEND/STATS/ROSTERS.BIN, ROSTERS_INJ.BIN, ROSTERS_LIVE.BIN).

A new franchise copies its teams from these: names, abbreviations, home parks, broadcast calls. Editing them
here sets up how every new franchise starts; existing franchise saves are not touched. The three files are kept
in step (the game picks one depending on the roster options), and each is backed up first with a stock copy.
"""
from __future__ import annotations

import os

from . import gamefiles
from .le90 import LE90File
from .teams import Team, Teams

STATS = ("FRONTEND", "STATS")
FILES = ("ROSTERS.BIN", "ROSTERS_INJ.BIN", "ROSTERS_LIVE.BIN")


def paths(romfs: str) -> list[tuple[str, ...]]:
    return [(*STATS, n) for n in FILES if os.path.exists(os.path.join(romfs, *STATS, n))]


class Rosters:
    def __init__(self, romfs: str):
        self.romfs = romfs
        self.rels = paths(romfs)
        if not self.rels:
            raise FileNotFoundError(f"No roster files (ROSTERS.BIN) under {os.path.join(romfs, *STATS)}")
        self.dbs = []
        for rel in self.rels:
            with open(os.path.join(romfs, *rel), "rb") as f:
                self.dbs.append(LE90File(f.read()))
        self.teams = Teams(self.dbs[0])             # what the app shows: ROSTERS.BIN

    def set(self, index: int, **changes) -> Team:
        """Apply the same changes to the team in every roster file and write them (after a backup)."""
        self.set_many({index: changes})
        return self.teams.teams[index]

    def set_many(self, edits: dict[int, dict]) -> None:
        """Several teams' changes in one go: one backup, one write per file."""
        all_teams = [self.teams] + [Teams(db) for db in self.dbs[1:]]
        for index, changes in edits.items():          # validate everywhere before writing anything
            for t in all_teams:
                t.set(t.teams[index], **changes)
        gamefiles.backup(self.romfs, self.rels)
        for rel, db in zip(self.rels, self.dbs):
            path = os.path.join(self.romfs, *rel)
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(db.raw)
            os.replace(tmp, path)
