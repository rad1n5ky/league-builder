"""League files: one small file that rebuilds a whole league setup on any install.

Every change made in the app (team edits, logos, uniforms, rally names, broadcast fixes, realignment, farm
systems) is recorded as a step in a journal (league.json in the app's data folder). Exporting writes the journal
to a .showleague file; importing puts the install back to stock and replays the steps in order, so the result is
the same on every install. The file holds names and choices only, no game data, so it can be shared.

Each game install (romfs folder) has its own journal, since each install is its own league.
The journal is "complete" when it started from stock files: after a restore to stock, or when nothing had been
changed before the first step. Changes made before the journal existed (app 0.5 and earlier) aren't in it.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from .paths import data_dir

FORMAT = 1
EXT = ".showleague"


def _path(romfs: str) -> str:
    key = hashlib.sha1(os.path.normcase(os.path.abspath(romfs)).encode("utf-8")).hexdigest()[:12]
    folder = os.path.join(data_dir(), "leagues")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{key}.json")


def load(romfs: str) -> dict:
    try:
        with open(_path(romfs), encoding="utf-8") as f:
            j = json.load(f)
        if isinstance(j.get("steps"), list):
            return j
    except (OSError, ValueError):
        pass
    return {"name": "", "game_folder": romfs, "steps": [], "complete": _is_stock(romfs)}


def _is_stock(romfs: str) -> bool:
    """Whether every file this app has a stock copy of is still stock in this install."""
    import filecmp
    from . import gamefiles
    root = gamefiles.originals_root()
    for rel in gamefiles.stock_files():
        here = os.path.join(romfs, *rel)
        if os.path.isfile(here) and not filecmp.cmp(here, os.path.join(root, *rel), shallow=False):
            return False
    return True


def ensure(romfs: str) -> None:
    """Start the journal before anything is changed, so a fresh install's is complete."""
    if not os.path.exists(_path(romfs)):
        _store(romfs, load(romfs))


def _store(romfs: str, j: dict) -> None:
    path = _path(romfs)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(j, f, indent=2)
    os.replace(path + ".tmp", path)


def record(romfs: str, step: dict, label: str) -> None:
    j = load(romfs)
    j["steps"].append(step | {"label": label})
    _store(romfs, j)


def reset(romfs: str, name: str = "") -> None:
    """After the game files are back to stock: an empty, complete journal."""
    _store(romfs, {"name": name, "game_folder": romfs, "steps": [], "complete": True})


def rename(romfs: str, name: str) -> None:
    j = load(romfs)
    j["name"] = name.strip()
    _store(romfs, j)


def export(romfs: str, name: str, app_version: str) -> dict:
    j = load(romfs)
    return {"format": FORMAT, "name": name.strip() or j.get("name") or "My league", "app": app_version,
            "game": "MLB The Show 26 (Switch 1.0.20, PC port)", "exported": time.strftime("%Y-%m-%d"),
            "complete": j.get("complete", False), "steps": j["steps"]}


OPS = ("teams", "branding", "realign", "farm")


def check(preset: dict) -> list[dict]:
    """The steps of a league file, or ValueError if it isn't one."""
    if not isinstance(preset, dict) or preset.get("format") != FORMAT or not isinstance(preset.get("steps"), list):
        raise ValueError("That isn't a league file from this app.")
    for i, s in enumerate(preset["steps"], 1):
        if not isinstance(s, dict) or s.get("op") not in OPS:
            raise ValueError(f"Step {i} of the league file isn't one this version knows.")
    return preset["steps"]
