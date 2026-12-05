"""Relocation swap between a Major League team and a minor-league club (the Cardinals become Nashville, the Nashville
Sounds become a St. Louis club). Each roster stays in its slot; the identities change places.

Swapped: city, name, abbreviation, team colours and home park (roster files), uniforms (by slot), and logos: the
club's slot gets the MLB team's main logos, and the MLB slot gets the club's logo everywhere the majors have one
(main, City Connect, pins, stats badge, chalk, cap pictures). The rally name becomes the club's nickname when it
fits. Left with their slots: rosters, coaches, last season's stats, broadcast ids (use "Update" on the broadcast),
menu videos, and the club's parent team (Farm systems).
"""
from __future__ import annotations

import os

from . import branding, farm, gamefiles
from . import uniforms as U
from .le90 import LE90File
from .logos import DESC, LOGO_DIR, MLB_CODES, PACKS, Pack

STATS = ("FRONTEND", "STATS")
ROSTER_FILES = ("ROSTERS.BIN", "ROSTERS_INJ.BIN", "ROSTERS_LIVE.BIN")
KEEP = ("LEAGUE_INX", "DIVISION_INX", "TEAM_INX", "AUDIO_LOCATION", "AUDIO_NAME")   # belong to the slot
DEFAULT_PARK = 65535


def club_key(club: int) -> str:
    return f"{farm.level_of(club)}_{farm.CODES[club]}"


def _swap_profiles(db: LE90File, mlb: int, club: int) -> None:
    prof = db.table("D_TEAM_PROF")
    for f in ("STADIUM_LASTGEN", "STADIUM_NEXTGEN"):      # "the slot's own park": pin the MLB one so it travels
        if prof.rows[mlb][f] == DEFAULT_PARK:
            db.patch(prof, mlb, f, mlb)
    keep = {i: {f: prof.rows[i][f] for f in KEEP if f in prof.rows[i]} for i in (mlb, club)}
    n = db.structs["D_TEAM_PROF"].row_size
    a, b = prof.row_offsets[mlb], prof.row_offsets[club]
    db.raw[a:a + n], db.raw[b:b + n] = bytes(db.raw[b:b + n]), bytes(db.raw[a:a + n])
    prof = db.table("D_TEAM_PROF")
    for i, fields in keep.items():
        for f, v in fields.items():
            db.patch(prof, i, f, v)
    ca, cb = prof.children[mlb].get("D_TEAM_COLORS"), prof.children[club].get("D_TEAM_COLORS")
    if ca and cb and len(ca.rows) == len(cb.rows) and ca.rows:
        m = len(ca.rows) * db.structs["D_TEAM_COLORS"].row_size
        x, y = ca.row_offsets[0], cb.row_offsets[0]
        db.raw[x:x + m], db.raw[y:y + m] = bytes(db.raw[y:y + m]), bytes(db.raw[x:x + m])


def _main_logos(pack: Pack, prefix: str) -> dict[str, bytes]:
    """{suffix ('' or '_n'): descriptor} of a team's main logo (not City Connect) in one pack."""
    out = {}
    for suffix in ("", "_n"):
        name = prefix + suffix
        if name in pack.entries:
            o = pack.entries[name]
            out[suffix] = bytes(pack.d[o + DESC.start:o + DESC.stop])
    return out


def swap(romfs: str, mlb: int, club: int) -> dict:
    if not 0 <= mlb < 30:
        raise ValueError("Choose a Major League team.")
    if farm.level_of(club) is None:
        raise ValueError("Choose a minor-league club.")
    rels = [(*STATS, n) for n in ROSTER_FILES if os.path.exists(os.path.join(romfs, *STATS, n))]
    if not rels:
        raise FileNotFoundError("The game's roster files (FRONTEND/STATS) weren't found.")
    dbs = {rel: LE90File(open(os.path.join(romfs, *rel), "rb").read()) for rel in rels}
    prof = dbs[rels[0]].table("D_TEAM_PROF")
    mlb_name = f"{prof.rows[mlb]['CITY_NAME']} {prof.rows[mlb]['TEAM_NAME']}".strip()
    club_name = f"{prof.rows[club]['CITY_NAME']} {prof.rows[club]['TEAM_NAME']}".strip()
    club_nick = prof.rows[club]["TEAM_NAME"].strip()

    folder = os.path.join(romfs, *LOGO_DIR)
    packs = [n for n in PACKS if os.path.exists(os.path.join(folder, n))]
    unis = [r for r in (U.UNIS, U.RULES) if os.path.exists(os.path.join(romfs, *r))]
    gamefiles.backup(romfs, rels + [(*LOGO_DIR, n) for n in packs] + unis)

    # roster files
    for rel, db in dbs.items():
        _swap_profiles(db, mlb, club)
        path = os.path.join(romfs, *rel)
        with open(path + ".tmp", "wb") as f:
            f.write(db.raw)
        os.replace(path + ".tmp", path)

    # logos: keep the MLB team's main art, give the MLB slot the club's art everywhere, then hand the kept art down
    code, ckey = MLB_CODES[mlb], club_key(club)
    fam, ccode = ckey.split("_", 1)
    kept = {}
    for n in packs:
        p = Pack(os.path.join(folder, n))
        digit = n[4] if n.startswith("LOGO") and n[4:5].isdigit() else None
        if digit:
            kept[n] = _main_logos(p, f"logo{digit}_{code}")
    logo_changes = branding.apply_logos(romfs, mlb, ckey)
    handed = 0
    for n, art in kept.items():
        p = Pack(os.path.join(folder, n))
        target = f"logo{n[4]}{fam}_{ccode}"
        for suffix, desc in art.items():
            if target + suffix in p.entries:
                o = p.entries[target + suffix]
                p.d[o + DESC.start:o + DESC.stop] = desc
                handed += 1
        p.save()

    # uniforms
    moved = 0
    if unis:
        up, rp = U.paths(romfs)
        u, r = U.load(up), U.load(rp)
        if any(x.get("gameid") == club for x in u.get("uniforms", [])):
            moved = U.swap_slots(u, r, mlb, club)[0]
            U.dump(u, up)
            U.dump(r, rp)
        else:
            moved = -1          # the game has no uniforms for this club: the MLB slot keeps the ones it has

    # rally name
    rally = ""
    try:
        rally = branding.set_rally(romfs, mlb, club_nick)
    except (ValueError, OSError, KeyError, IndexError):
        rally = ""
    return {"mlb": mlb_name, "club": club_name, "level": farm.LEVEL_NAMES[farm.level_of(club)],
            "logos": len(logo_changes) + handed, "uniforms": moved,
            "rally": rally.replace("^e^", "") if rally else ""}
