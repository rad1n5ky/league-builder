"""The two versions of the game League Builder works with.

switch   Fastball (sam110411/fastball): <install>/game/romfs, saves in <install>/profile/save/<32 hex digits>
ps5      FastballX (sam110411/fastballx): <install>/game/app0, saves in <install>/game/_sd/savedata

On the PS5 version app0 holds links to the player's own copy of the game. overlay.py makes changing a file there safe.
"""
from __future__ import annotations

import os

# what the PS5 version can't do yet: its uniforms have other sizes and textures than the Switch ones
PS5_ART = "Uniforms made for the Switch version don't fit the PS5 version."


class ReadOnlyGame(RuntimeError):
    pass


def find_data(folder: str) -> str | None:
    """The folder with the game's data (FRONTEND in it), from the install folder, a folder inside it or the data itself."""
    if not folder:
        return None
    for rel in ((), ("romfs",), ("game", "romfs"), ("MLBTS", "game", "romfs"), ("app0",), ("game", "app0")):
        cand = os.path.join(folder, *rel)
        if os.path.isdir(os.path.join(cand, "FRONTEND")):
            return cand
    return None


def is_ps5(data: str | None) -> bool:
    """Whether this data folder (or any folder of a game copy) is the PS5 version's."""
    return bool(data) and not os.path.isdir(os.path.join(data, "NSW")) and (
        os.path.isdir(os.path.join(data, "PS5")) or os.path.isfile(os.path.join(data, "eboot.bin")))


def install_root(folder: str) -> str | None:
    """FastballX's own folder (the one with FastballX.exe), from it or a folder inside it."""
    d = os.path.abspath(folder) if folder else ""
    for _ in range(3):
        if d and os.path.isfile(os.path.join(d, "FastballX.exe")):
            return d
        d = os.path.dirname(d)
    return None


def saves_folder(folder: str) -> str:
    """Where the game in this folder keeps its saves (it may not have made the folder yet)."""
    data = find_data(folder)
    if is_ps5(data):
        root = install_root(folder)
        return os.path.join(os.path.join(root, "game") if root else os.path.dirname(data), "_sd", "savedata")
    return os.path.join(folder, "profile", "save")


def rel_in(data: str, rel) -> tuple[str, ...]:
    """A game file's path in this install. League Builder names files as the Switch version does (NSW/..., .NSW_EN);
    the PS5 version has PS5/..., .PS5 and .PS5_EN. Everything else is the same in both."""
    rel = tuple(rel)
    if rel and rel[0] == "NSW" and is_ps5(data):
        rel = ("PS5",) + rel[1:]
        if rel[-1].endswith(".NSW_EN"):
            rel = rel[:-1] + (rel[-1][:-7] + ".PS5_EN",)
        elif rel[-1].endswith(".NSW"):
            rel = rel[:-1] + (rel[-1][:-4] + ".PS5",)
    return rel


def at(data: str, *rel: str) -> str:
    """The full path of a game file or folder named the Switch way."""
    return os.path.join(data, *rel_in(data, rel))
