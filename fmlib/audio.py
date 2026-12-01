"""Broadcast call lists, read from the user's own game files (never shipped with this tool).

FRONTEND/CUSTOMTEAMLOCATIONS.TDT and CUSTOMTEAMNAMES.TDT are tab-separated "name<TAB>id" lines.
AUDIO_LOCATION in the team table is a city id (1001-1339); AUDIO_NAME is a nickname id (2001-2400).
"""
from __future__ import annotations

import os

NONE = 65535


def _read(path: str) -> dict[int, str]:
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("latin-1")
    for line in text.splitlines():
        parts = line.rstrip("\r").split("\t")
        if len(parts) >= 2 and parts[-1].strip().isdigit():
            out[int(parts[-1])] = parts[0].strip()
    return out


def frontend_dir(romfs: str) -> str:
    return os.path.join(romfs, "FRONTEND")


def load(romfs: str | None) -> tuple[dict[int, str], dict[int, str]]:
    """(cities, nicknames) from the game's romfs folder; empty if not available."""
    if not romfs:
        return {}, {}
    fe = frontend_dir(romfs)
    return (_read(os.path.join(fe, "CUSTOMTEAMLOCATIONS.TDT")),
            _read(os.path.join(fe, "CUSTOMTEAMNAMES.TDT")))


def find_romfs(game_folder: str) -> str | None:
    """Accept the install folder, its game folder or romfs itself."""
    for cand in (game_folder, os.path.join(game_folder, "romfs"), os.path.join(game_folder, "game", "romfs"),
                 os.path.join(game_folder, "MLBTS", "game", "romfs")):
        if os.path.isdir(os.path.join(cand, "FRONTEND")):
            return cand
    return None
