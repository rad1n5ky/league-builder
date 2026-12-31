"""Realignment: swap two Major League teams between slots.

A team's division and league come from its slot (0-4 AL East ... 25-29 NL West), so moving a team to another
division means exchanging everything that makes it that team with the team in the other slot:

  roster files (FRONTEND/STATS/ROSTERS*.BIN)  name, city, abbreviation, home park, broadcast ids, team colours,
                                              last season's team stats, the 26-man roster and lineups, coaches
  player files (PLAYERS*.BIN)                 each player's team (byte 0 of PLR_PROFS.SIGNED_PACK)
  logos (NSW/UI/ART/TEXTURES/*.TEX)           every image named after the two teams' codes is exchanged, except
                                              ballpark pictures (STADIUMSELECT, STADIUMLOGOS), which stay with the park
  uniforms (MLBUNIS/MLBUNIRULES.JSON)         the two slots' uniforms and wear rules
  rally names (COMMON.NSW_EN)                 "Go, ___!" (exchanged when each fits the other's space)
  commentary (NSW/AUDIO/*.TBL)                team lines filed under each slot are exchanged, so each team keeps
                                              its own calls; ballpark lines stay with the park
  team videos and bat weights                 menu backgrounds (the coloured city backdrop on Franchise Home), logo
                                              fly-ins, home-run animations (CROSS/MOVIES/**/*_<TEAM>.BK2),
                                              NSW/OBJECTS/BATWEIGHTS/BATWEIGHT_<TEAM>.TEX

  farm system                                 the two teams' Triple-A, Double-A and High-A clubs, with their
                                              players, logos and uniforms (farm.py)

Because it is a pure exchange of slot-keyed data, earlier relocations travel with their team. The two teams' colours
(GAMECOLORS) follow when the step is recorded (teamcolors.py). What doesn't move: anything only the game program knows
about a slot, such as the crowd's colours.
Every file is backed up first and keeps a stock copy (gamefiles).
"""
from __future__ import annotations

import os
import re
import struct

from .builds import at
from . import branding, farm, gamefiles, overlay
from . import commentary as C
from . import uniforms as U
from .le90 import LE90File
from .logos import DESC, LOGO_DIR, MLB_CODES, PARK_PACKS, Pack

STATS = ("FRONTEND", "STATS")
SLOT_FIELDS = ("LEAGUE_INX", "DIVISION_INX", "TEAM_INX")      # belong to the slot, not the team
DEFAULT_PARK = 65535


def _files(romfs: str, names) -> list[tuple[str, ...]]:
    return [(*STATS, n) for n in names if os.path.exists(at(romfs, *STATS, n))]


def _swap_bytes(raw: bytearray, a: int, b: int, n: int) -> None:
    raw[a:a + n], raw[b:b + n] = bytes(raw[b:b + n]), bytes(raw[a:a + n])


def _swap_rows(db: LE90File, table: str, a: int, b: int):
    t = db.table(table)
    _swap_bytes(db.raw, t.row_offsets[a], t.row_offsets[b], db.structs[table].row_size)
    return t


def _swap_child(db: LE90File, parent, child: str, a: int, b: int) -> None:
    ta, tb = parent.children[a].get(child), parent.children[b].get(child)
    if not ta or not tb:
        return
    if len(ta.rows) != len(tb.rows):
        raise ValueError(f"{child}: teams {a} and {b} have different row counts")
    if ta.rows:
        _swap_bytes(db.raw, ta.row_offsets[0], tb.row_offsets[0], len(ta.rows) * db.structs[child].row_size)


def swap_rosters(db: LE90File, a: int, b: int) -> None:
    """Exchange two teams in one roster file (ROSTERS*.BIN), keeping each slot's league and division."""
    prof = db.table("D_TEAM_PROF")
    keep = {i: {f: prof.rows[i][f] for f in SLOT_FIELDS} for i in (a, b)}
    for i in (a, b):                       # a default park means "this slot's park": pin it so it travels
        for f in ("STADIUM_LASTGEN", "STADIUM_NEXTGEN"):
            if prof.rows[i][f] == DEFAULT_PARK:
                db.patch(prof, i, f, i)
    prof = _swap_rows(db, "D_TEAM_PROF", a, b)
    prof = db.table("D_TEAM_PROF")
    for i in (a, b):
        for f, v in keep[i].items():
            db.patch(prof, i, f, v)
    _swap_child(db, prof, "D_TEAM_COLORS", a, b)
    for t in ("D_TEAM_STATS", "D_COACH_STAFF"):
        if t in db.structs:
            _swap_rows(db, t, a, b)
    hl = _swap_rows(db, "D_ROSTER_HLPR", a, b)
    _swap_child(db, db.table("D_ROSTER_HLPR"), "D_LINEUP", a, b)


def swap_players(db: LE90File, a: int, b: int) -> int:
    """Move every player of team a to b and vice versa (PLAYERS*.BIN). Returns how many moved."""
    t = db.table("PLR_PROFS")
    off = db.structs["PLR_PROFS"].by_name["SIGNED_PACK"].offset
    moved = 0
    for o in t.row_offsets:
        team = db.raw[o + off]
        if team in (a, b):
            db.raw[o + off] = b if team == a else a
            moved += 1
    return moved


# ---------- game files ----------
def _code_rx(code: str) -> re.Pattern:
    return re.compile(r"(?<=_)" + re.escape(code) + r"(?=$|_)")


def swap_logos(folder: str, a: int, b: int) -> tuple[list[str], list[tuple[str, str]]]:
    """Exchange every image named after the two teams' codes, pack by pack. Returns (packs changed, pairs).
    Some files use another name for a team (logos.ALIASES); each team's names are tried in turn."""
    from .logos import code_names
    na, nb = code_names(MLB_CODES[a]), code_names(MLB_CODES[b])
    changed, pairs = [], []
    for name in sorted(os.listdir(folder)):
        if not name.upper().endswith(".TEX") or name.upper() in PARK_PACKS:
            continue
        path = os.path.join(folder, name)
        try:
            p = Pack(path)
        except (ValueError, OSError):
            continue
        mine, used = [], set()
        for ca in na:
            ra = _code_rx(ca)
            for n in p.entries:
                if n in used or FAMILY_LOGO.match(n):   # aaa_col, wbc_col...: another team that shares the code
                    continue
                if ra.search(n):
                    for cb in nb:
                        other = ra.sub(cb, n)
                        if other in p.entries and other not in used:
                            mine.append((n, other))
                            used.update((n, other))
                            break
        for x, y in mine:
            ox, oy = p.entries[x], p.entries[y]
            _swap_bytes(p.d, ox + DESC.start, oy + DESC.start, DESC.stop - DESC.start)
            pairs.append((f"{name}:{x}", f"{name}:{y}"))
        if mine:
            changed.append(path)
            p.save()
    return changed, pairs


FAMILY_LOGO = re.compile(r"^logo\d[a-z]+_")

FILE_CODES = [c.upper() if c != "was" else "WSH" for c in MLB_CODES]     # codes used in file names
TEAM_FILE_DIRS = (("CROSS", "MOVIES"), ("NSW", "OBJECTS", "BATWEIGHTS"))


def team_file_pairs(romfs: str, a: int, b: int) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """Files named after team a with a matching file for team b in the same folder (BG_ATL.BK2 / BG_BAL.BK2)."""
    ca, cb = FILE_CODES[a], FILE_CODES[b]
    pairs = []
    for top in TEAM_FILE_DIRS:
        root = at(romfs, *top)
        for dirpath, _, files in os.walk(root, followlinks=True):
            have = {f.upper(): f for f in files}
            for f in files:
                stem, ext = os.path.splitext(f)
                parts = stem.upper().split("_")
                if ca not in parts:
                    continue
                other = "_".join(cb if p == ca else p for p in parts) + ext.upper()
                if other in have:
                    rel = top + tuple(x for x in os.path.relpath(dirpath, root).split(os.sep) if x != ".")
                    pairs.append(((*rel, f), (*rel, have[other])))
    return pairs


def swap_files(romfs: str, pairs) -> None:
    for x, y in pairs:
        px, py = at(romfs, *x), at(romfs, *y)
        overlay.guard(px)
        overlay.guard(py)
        tmp = px + ".swap"
        os.replace(px, tmp)
        os.replace(py, px)
        os.replace(tmp, py)


def _id_rx(slot: int) -> re.Pattern:
    return re.compile(rf"(?<=[_\-\s])(0*){slot}(?=$|[_.\-]|[a-d]?[_.])")


def swap_commentary(audio_folder: str, a: int, b: int) -> dict[str, int]:
    """Exchange the team lines filed under each slot, bank by bank. Returns {bank: pairs swapped}."""
    codea, codeb = MLB_CODES[a].upper(), MLB_CODES[b].upper()
    words = C._words(C.MLB[a][0] + C.MLB[a][1] + C.MLB[b][0] + C.MLB[b][1])
    out = {}
    for name in C.present(audio_folder):
        bank = C.Bank(audio_folder, name)
        aids = C.audio_ids(bank)                 # the audio files number teams in an older order
        ida, nb = _id_rx(aids[a]), aids[b]
        n = 0
        for folder, items in bank.by_folder.items():
            if "stadium" in folder:
                continue
            files = {f.lower(): (v, sc) for v, _, f, sc in items}
            for v, _, f, sc in items:
                cands = []
                m = ida.search(f)
                if m:
                    width = len(m.group(0))
                    cands.append(ida.sub(lambda mm: str(nb).zfill(width) if mm.group(1) else str(nb), f, count=1))
                if re.search(rf"(?<=_){codea}(?=[_.])", f):
                    cands.append(re.sub(rf"(?<=_){codea}(?=[_.])", codeb, f, count=1))
                for c in cands:
                    other = files.get(c.lower())
                    if not other:
                        continue
                    v2, sc2 = other
                    team_line = words.search(sc or "") or words.search(sc2 or "")
                    if not team_line or C.PARK_LINE.search(sc or "") or C.PARK_LINE.search(sc2 or ""):
                        continue
                    ra_, rb_ = bank.record(v), bank.record(v2)
                    bank.t[0x64 + v * C.REC:0x64 + (v + 1) * C.REC] = rb_
                    bank.t[0x64 + v2 * C.REC:0x64 + (v2 + 1) * C.REC] = ra_
                    n += 1
                    break
        if n:
            bank.save()
        out[name] = n
    return out


def swap(romfs: str, a: int, b: int) -> dict:
    """Swap MLB teams a and b between their slots, everywhere. Returns a summary."""
    if a == b or not (0 <= a < 30 and 0 <= b < 30):
        raise ValueError("Choose two different Major League teams.")
    rosters = _files(romfs, ("ROSTERS.BIN", "ROSTERS_INJ.BIN", "ROSTERS_LIVE.BIN"))
    players = _files(romfs, ("PLAYERS.BIN", "PLAYERS_INJ.BIN", "PLAYERS_LIVE.BIN"))
    if not rosters or not players:
        raise FileNotFoundError("The game's roster and player files (FRONTEND/STATS) weren't found.")
    org = farm.org_perm(a, b)
    dbs = {}
    for rel in rosters + players:                                   # read and change everything in memory first
        with open(at(romfs, *rel), "rb") as f:
            dbs[rel] = LE90File(f.read())
    names = {}
    for rel in rosters:
        prof = dbs[rel].table("D_TEAM_PROF")
        names.setdefault("a", f"{prof.rows[a]['CITY_NAME']} {prof.rows[a]['TEAM_NAME']}".strip())
        names.setdefault("b", f"{prof.rows[b]['CITY_NAME']} {prof.rows[b]['TEAM_NAME']}".strip())
        swap_rosters(dbs[rel], a, b)
        farm.move_identities(dbs[rel], org)          # the farm system goes with its team, prospects and all
        farm.move_rosters(dbs[rel], org)
    moved = prospects = 0
    for rel in players:
        moved = swap_players(dbs[rel], a, b)
        prospects = farm.move_players(dbs[rel], org)
        farm.move_coaches(dbs[rel], {a: b, b: a} | org)

    # everything else that will change, for the backup
    tex = at(romfs, *LOGO_DIR)
    tex_files = [(*LOGO_DIR, n) for n in sorted(os.listdir(tex)) if n.upper().endswith(".TEX")] if os.path.isdir(tex) else []
    audio_folder = C.banks_folder(romfs)
    tbls = [(*C.AUDIO_DIR, n + ".TBL") for n in C.present(audio_folder)] if os.path.isdir(audio_folder) else []
    unis = [r for r in (U.UNIS, U.RULES) if os.path.exists(at(romfs, *r))]
    rally = [branding.RALLY_FILE] if os.path.exists(at(romfs, *branding.RALLY_FILE)) else []
    file_pairs = team_file_pairs(romfs, a, b)
    dest = gamefiles.backup(romfs, rosters + players + tex_files + tbls + unis + rally
                            + [p for pair in file_pairs for p in pair])

    for rel, db in dbs.items():
        path = at(romfs, *rel)
        gamefiles.save(path, db.raw)
    summary = {"a": names["a"], "b": names["b"], "players": moved, "prospects": prospects, "backup": dest}
    if tex_files:
        summary["logo_pairs"] = len(swap_logos(tex, a, b)[1])
        summary["farm_logos"] = farm.move_logos(tex, org)
    if unis:
        summary["uniforms"] = sum(branding.swap_uniforms_nobackup(romfs, a, b))
        summary["farm_uniforms"] = farm.move_uniforms(romfs, org)
    if rally:
        summary["rally"] = branding.swap_rally_nobackup(romfs, a, b)
    if tbls:
        summary["commentary"] = sum(swap_commentary(audio_folder, a, b).values())
    swap_files(romfs, file_pairs)
    summary["team_files"] = len(file_pairs)
    return summary
