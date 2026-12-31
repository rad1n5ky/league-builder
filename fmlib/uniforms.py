"""Uniform files (game romfs, FRONTEND/UNIFORMS), read from and written to the user's own game folder.

MLBUNIS.JSON     every uniform; `gameid` is the team slot that owns it (same numbering as the team table).
MLBUNIRULES.JSON when a team wears what; `teamid` is the team slot, `uni_id`/`pants_id`/`cap_id` are MLBUNIS ids.

Swapping two slots in both files makes each slot wear the other's uniforms on the other's schedule.
These are game files, so a change applies to every mode in that install.
"""
from __future__ import annotations

import json
import os

from .builds import at

UNIS = ("FRONTEND", "UNIFORMS", "MLBUNIS.JSON")
RULES = ("FRONTEND", "UNIFORMS", "MLBUNIRULES.JSON")


def load(path: str) -> dict:
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8-sig"))


def dump(doc: dict, path: str) -> None:
    """Same shape the game ships: 4-space indent, CRLF, UTF-8 without BOM."""
    text = json.dumps(doc, indent=4, ensure_ascii=False).replace("\n", "\r\n")
    from .gamefiles import save
    save(path, text.encode("utf-8"))


def owned(unis: dict, slot: int) -> list[dict]:
    return [u for u in unis["uniforms"] if u["gameid"] == slot]


def swap_slots(unis: dict, rules: dict, a: int, b: int) -> tuple[int, int]:
    """Swap every uniform and wear rule between team slots a and b. Returns (uniforms moved, rules moved)."""
    moved_u = moved_r = 0
    for u in unis["uniforms"]:
        if u["gameid"] in (a, b):
            u["gameid"] = b if u["gameid"] == a else a
            moved_u += 1
    for r in rules["uni_rules"]:
        if r["teamid"] in (a, b):
            r["teamid"] = b if r["teamid"] == a else a
            moved_r += 1
    rules["uni_rules"].sort(key=lambda r: r["teamid"])  # the game ships them grouped by team
    return moved_u, moved_r


def paths(romfs: str) -> tuple[str, str]:
    return at(romfs, *UNIS), at(romfs, *RULES)
