"""Each team's two colours on the scorebug, player cards, line-ups and team select: NSW/UI/GAMECOLORS.NSW (PS5/UI/
GAMECOLORS.PS5 on the PS5 version, the same 4,032 bytes).

227 rows of 16 bytes from 0x18c: first colour RGBA, second colour RGBA, 4 flag bytes, u32. Rows 0-153 go by team slot,
154-183 are the 30 Major League teams' City Connect colours (shown with a City Connect uniform). The fourth flag byte is 1
when the first colour is dark, the u32 is 1 when the second one is. A row whose colours aren't opaque is empty.

The rows go by slot, so they are moved whenever teams change slots. update() works the table out from the recorded
league steps, so leagues made before this existed get the right colours too.
"""
from __future__ import annotations

import os
import re

from . import farm, gamefiles
from .builds import at

REL = ("NSW", "UI", "GAMECOLORS.NSW")
SIZE, START, ROW, CC = 4032, 0x18C, 16, 154
KINDS = ("main", "cc")                       # a team's own colours, its City Connect colours
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def _row(kind: str, slot: int) -> int:
    return START + ROW * (slot + (CC if kind == "cc" else 0))


def _valid(d: bytes) -> bool:
    return len(d) == SIZE and b"VOIDASS0" in d[:0x68] and sum(_pair(d, "main", s) is not None for s in range(30)) >= 25


def _read(path: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            d = f.read()
    except OSError:
        return None
    return d if _valid(d) else None


def _pair(d: bytes, kind: str, slot: int) -> list[str] | None:
    o = _row(kind, slot)
    if d[o + 3] != 255 or d[o + 7] != 255:
        return None
    return ["#" + d[o:o + 3].hex(), "#" + d[o + 4:o + 7].hex()]


def colors(romfs: str) -> dict:
    """{"main": {slot: [first, second]}, "cc": {...}} for the franchise's teams; {} if the game's table can't be read."""
    d = _read(at(romfs, *REL))
    if d is None:
        return {}
    every = {"main": [*range(30), *range(35, 125)], "cc": range(30)}
    return {k: {s: p for s in every[k] if (p := _pair(d, k, s))} for k in KINDS}


def _dark(rgb: bytes) -> bool:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 150


def check(value) -> dict:
    """{"main": [first, second], "cc": [...]} (either or both) as given by the app or a league file, or ValueError."""
    if not isinstance(value, dict) or not value or not set(value) <= set(KINDS):
        raise ValueError("Choose the team's colours first.")
    for pair in value.values():
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(c, str) and _HEX.fullmatch(c) for c in pair):
            raise ValueError("Colours are written like #17426d.")
    return {k: [c.lower() for c in v] for k, v in value.items()}


def _put(d: bytearray, kind: str, slot: int, pair: list[str]) -> None:
    o = _row(kind, slot)
    a, b = (bytes.fromhex(c[1:]) for c in pair)
    d[o:o + 8] = a + b"\xff" + b + b"\xff"
    d[o + 11] = _dark(a)
    d[o + 12:o + 16] = int(_dark(b)).to_bytes(4, "little")


def _move(d: bytearray, kind: str, perm: dict[int, int]) -> None:
    """perm: slot -> the slot its new team comes from. A team without colours of its own takes on the slot's."""
    old = bytes(d)
    for tgt, src in perm.items():
        if _pair(old, kind, src):
            a, b = _row(kind, tgt), _row(kind, src)
            d[a:a + ROW] = old[b:b + ROW]


def step(d: bytearray, s: dict) -> None:
    """What one recorded change does to the table. City Connect colours go with a realigned team; in a swap with a
    minor-league club they stay, like the City Connect uniform calendar."""
    op = s.get("op")
    if op == "realign":
        a, b = int(s["a"]), int(s["b"])
        _move(d, "main", {a: b, b: a} | farm.org_perm(a, b))
        _move(d, "cc", {a: b, b: a})
    elif op == "clubswap":
        a, b = int(s["mlb"]), int(s["club"])
        _move(d, "main", {a: b, b: a})
    elif op == "levelswap":
        a, b = int(s["a"]), int(s["b"])
        _move(d, "main", {a: b, b: a})
    elif op == "farm":
        _move(d, "main", {farm.AFFILIATES[lv][int(m)]: int(c) for lv, picks in s["wanted"].items() for m, c in picks.items()})
    elif op == "branding" and s.get("action") == "colors":
        for kind, pair in check(s["value"]).items():
            _put(d, kind, int(s["index"]), pair)


def _replay(d: bytes, steps: list[dict]) -> bytes:
    out = bytearray(d)
    for s in steps:
        step(out, s)
    return bytes(out)


def update(romfs: str, before: list[dict], new: dict) -> bool:
    """After the change `new` to a league that had the steps `before`. If something else has edited the table since
    League Builder last wrote it, only this change is made on top of that. Returns whether the file changed."""
    path = at(romfs, *REL)
    now = _read(path)
    if now is None:
        return False
    stock = _read(os.path.join(gamefiles.originals_root(romfs), *REL)) or now
    ours = now == stock or now == _replay(stock, before)
    out = _replay(stock, [*before, new]) if ours else _replay(now, [new])
    if out == now:
        return False
    gamefiles.backup(romfs, [REL])
    gamefiles.save(path, out)
    return True
