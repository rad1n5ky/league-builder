"""Relocation tools that change the game's own files: logos, uniforms, the team's rally name and the
announcers. Used by the app and the command line. These apply to every save in that install; every file is
backed up first and a stock copy is kept (see gamefiles)."""
from __future__ import annotations

import os
import struct

from . import audio
from . import commentary as C
from . import gamefiles
from . import uniforms as U
from .logos import IMPORTS, LOGO_DIR, MLB_CODES, PACKS, Pack, give_logos, import_logos, sources

RALLY_FILE = ("NSW", "UI", "DISPLAYTEXT", "COMMON.NSW_EN")
RALLY_HASH = 0x80657B75          # the display-text section with the 30 "Go, ___!" names, in team order


# ---------- logos ----------
def logo_sources(romfs: str) -> list[dict]:
    p = os.path.join(romfs, *LOGO_DIR, "LOGO1.TEX")
    return sources(Pack(p)) if os.path.exists(p) else []


def apply_logos(romfs: str, slot: int, src_key: str) -> list[tuple[str, str]]:
    folder = os.path.join(romfs, *LOGO_DIR)
    names = [n for n in PACKS if os.path.exists(os.path.join(folder, n))]
    packs = [Pack(os.path.join(folder, n)) for n in names]
    dst = MLB_CODES[slot]
    done = give_logos(packs, src_key, dst)
    if not done:
        raise ValueError(f"No logos found for '{src_key}'.")
    extra = sorted({i[0] for i in IMPORTS} - set(names))
    gamefiles.backup(romfs, [(*LOGO_DIR, n) for n in names + extra if os.path.exists(os.path.join(folder, n))])
    for p in packs:
        p.save()
    imported, _ = import_logos(folder, src_key, dst)
    return done + imported


# ---------- uniforms ----------
def uniform_sets(romfs: str) -> dict[int, str]:
    """Team slot -> the team whose uniforms that slot wears now (from the uniforms' team names)."""
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return {}
    out = {}
    for u in U.load(up).get("uniforms", []):
        out.setdefault(int(u.get("gameid", -1)), u.get("teamname") or f"Slot {u.get('gameid')}")
    out.pop(-1, None)
    return out


def swap_uniforms(romfs: str, a: int, b: int) -> tuple[int, int]:
    gamefiles.backup(romfs, [U.UNIS, U.RULES])
    return swap_uniforms_nobackup(romfs, a, b)


def swap_uniforms_nobackup(romfs: str, a: int, b: int) -> tuple[int, int]:
    up, rp = U.paths(romfs)
    unis, rules = U.load(up), U.load(rp)
    counts = U.swap_slots(unis, rules, a, b)
    U.dump(unis, up)
    U.dump(rules, rp)
    return counts


# ---------- rally name ("Go, ___!") ----------
def _rally_section(d: bytes) -> tuple[int, int, int]:
    """(section start, string base, count) of the rally-name table."""
    i = d.find(b"VOIDASS0")
    while i >= 0:
        if struct.unpack_from("<I", d, i + 8)[0] == RALLY_HASH:
            count = struct.unpack_from("<I", d, i + 0x10)[0]
            return i, i + 0x10, count
        i = d.find(b"VOIDASS0", i + 8)
    raise ValueError("Couldn't find the team rally names in COMMON.NSW_EN (different game version?)")


def rally_names(romfs: str) -> list[dict]:
    """[{text, max}] for the 30 teams, in slot order. max is how many bytes fit."""
    path = os.path.join(romfs, *RALLY_FILE)
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        d = f.read()
    s, base, n = _rally_section(d)
    size = struct.unpack_from("<I", d, s + 0x0C)[0]
    offs = [struct.unpack_from("<Q", d, base + 0x28 + 8 * k)[0] for k in range(n)]
    out = []
    for k, o in enumerate(offs):
        start = base + o
        end = base + offs[k + 1] if k + 1 < n else base + size
        text = d[start:d.index(b"\0", start)].decode("utf-8", "replace")
        out.append({"text": text, "max": end - start - 1})
    return out


def _write_rally(romfs: str, values: dict[int, str]) -> None:
    path = os.path.join(romfs, *RALLY_FILE)
    with open(path, "rb") as f:
        d = bytearray(f.read())
    s, base, n = _rally_section(bytes(d))
    names = rally_names(romfs)
    for slot, text in values.items():
        raw = text.encode("utf-8")
        start = base + struct.unpack_from("<Q", d, base + 0x28 + 8 * slot)[0]
        d[start:start + names[slot]["max"]] = raw + b"\0" * (names[slot]["max"] - len(raw))
    with open(path, "wb") as f:
        f.write(d)


def swap_rally_nobackup(romfs: str, a: int, b: int) -> str:
    """Exchange two teams' rally names where each fits the other's space. Returns what happened."""
    names = rally_names(romfs)
    ta, tb = names[a]["text"], names[b]["text"]
    fit_a = len(tb.encode("utf-8")) <= names[a]["max"]
    fit_b = len(ta.encode("utf-8")) <= names[b]["max"]
    if fit_a and fit_b:
        _write_rally(romfs, {a: tb, b: ta})
        return "swapped"
    return (f"not swapped: \"{tb if not fit_a else ta}\" doesn't fit; set the rally names in each team's "
            "Relocation section")


def set_rally(romfs: str, slot: int, text: str) -> str:
    path = os.path.join(romfs, *RALLY_FILE)
    with open(path, "rb") as f:
        d = bytearray(f.read())
    s, base, n = _rally_section(bytes(d))
    names = rally_names(romfs)
    raw = text.strip().encode("utf-8")
    if not raw:
        raise ValueError("The rally name can't be empty.")
    if len(raw) > names[slot]["max"]:
        raise ValueError(f"Too long: {names[slot]['max']} characters fit here (^e^ counts as 3).")
    start = base + struct.unpack_from("<Q", d, base + 0x28 + 8 * slot)[0]
    d[start:start + names[slot]["max"]] = raw + b"\0" * (names[slot]["max"] - len(raw))
    gamefiles.backup(romfs, [RALLY_FILE])
    with open(path, "wb") as f:
        f.write(d)
    return text.strip()


# ---------- announcers ----------
def fix_calls(romfs: str, slot: int, city: str, name: str, loc_id: int, name_id: int) -> dict:
    if not 0 <= slot < 30:
        raise ValueError("Only Major League slots (0-29) have their own commentary.")
    locs, names = audio.load(romfs)
    loc = loc_id if loc_id in locs else C.lookup_id(locs, city)
    nid = name_id if name_id in names else C.lookup_id(names, name)
    folder = C.banks_folder(romfs)
    C.relocate(folder, slot, city, name, loc, nid, write=False)      # check it all reads before backing up
    dest = gamefiles.backup(romfs, [(*C.AUDIO_DIR, b + ".TBL") for b in C.present(folder)])
    report = C.relocate(folder, slot, city, name, loc, nid)
    path = os.path.join(dest, "calls-changed.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("bank\tsample\thow\twas\t\tnow\n" + "\n".join(report) + "\n")
    kinds: dict[str, int] = {}
    for line in report:
        k = line.split("\t")[2].split(" (")[0]
        kinds[k] = kinds.get(k, 0) + 1
    return {"lines": len(report), "kinds": kinds, "report": path, "old": C.MLB[slot][1][0]}
