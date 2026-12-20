"""Farm systems: which minor-league clubs belong to each Major League team.

A new franchise links each MLB slot to three minor-league slots (Triple-A, Double-A, High-A). The links come
from the game program, not from a data file, and every franchise starts with the same ones (AFFILIATES below,
read from franchise saves). A minor league club's players sit on its own slot (ROSTERS*.BIN D_ROSTER_HLPR and
PLAYERS*.BIN team byte), so the prospects in slot 37 are always the Rays' prospects.

So a farm system is changed by moving club identities between slots of the same level: name, abbreviation,
home park, colours, last season's team stats, logos and uniforms. The players stay put, so the Rays' prospects
now play for whichever club sits in slot 37. Works for new franchises, like everything else in the app.

Realignment (realign.py) uses swap_org() to move whole affiliates, players included, with their MLB team.
"""
from __future__ import annotations

import os
import re

from . import gamefiles
from . import uniforms as U
from .le90 import LE90File
from .parks import DEFAULT_PARKS
from .logos import DESC, LOGO_DIR, Pack

STATS = ("FRONTEND", "STATS")
ROSTER_FILES = ("ROSTERS.BIN", "ROSTERS_INJ.BIN", "ROSTERS_LIVE.BIN")
SLOT_FIELDS = ("LEAGUE_INX", "DIVISION_INX", "TEAM_INX")

LEVELS = ("aaa", "aa", "a")
LEVEL_NAMES = {"aaa": "Triple-A", "aa": "Double-A", "a": "High-A"}
RANGES = {"aaa": range(35, 65), "aa": range(65, 95), "a": range(95, 125)}

# Each level's leagues and divisions, by place (slot). Triple-A and Double-A follow the roster file's league and
# division numbers; the game has none for High-A (it only simulates it), so those follow the real leagues.
LEAGUES = {
    "aaa": [("il", "International League", [("East", list(range(35, 45))), ("West", list(range(45, 55)))]),
            ("pcl", "Pacific Coast League", [("East", list(range(55, 60))), ("West", list(range(60, 65)))])],
    "aa": [("el", "Eastern League", [("Northeast", list(range(65, 71))), ("Southwest", list(range(71, 77)))]),
           ("sl", "Southern League", [("North", list(range(77, 81))), ("South", list(range(81, 85)))]),
           ("tl", "Texas League", [("North", list(range(85, 90))), ("South", list(range(90, 95)))])],
    "a": [("mwl", "Midwest League", [("East", list(range(95, 101))), ("West", list(range(101, 107)))]),
          ("sal", "South Atlantic League", [("North", [107, 108, 114, 109, 110, 111]),
                                            ("South", [112, 113, 115, 116, 117, 118])]),
          ("nwl", "Northwest League", [("", list(range(119, 125)))])],
}

# MLB slot -> minor-league slot, per level (D_AFFILIATIONS in a new franchise save)
AFFILIATES = {
    "aaa": [40, 44, 42, 37, 35, 36, 45, 54, 52, 53, 59, 63, 60, 64, 58,
            46, 38, 43, 39, 41, 48, 49, 51, 47, 50, 61, 55, 57, 56, 62],
    "aa": [73, 68, 70, 83, 67, 77, 71, 74, 86, 89, 91, 79, 93, 85, 92,
           82, 84, 65, 69, 75, 80, 78, 81, 72, 87, 90, 66, 88, 94, 76],
    "a": [107, 115, 109, 113, 124, 118, 98, 100, 104, 102, 112, 123, 99, 120, 116,
          117, 101, 108, 110, 111, 105, 95, 106, 114, 103, 121, 122, 97, 96, 119],
}

# stock abbreviation of each minor-league slot: logos are named after it (logo1aaa_dur), whatever the club is
# called now
CODES = dict(zip(range(35, 125), (
    "buf clt dur jax lhv nor roc swb syr wor col gwn ind iow lou mem nas oma stp tol "
    "abq elp okc rr sug lv rno sac sl tac "
    "bng hfd nh por rea som akr alt che eri hbg ric bir cha rct knx blx col mtg pns "
    "ark nwa spr tul wch ama cc fri mid sa "
    "day fw gl lc lan wm bel cr peo qc sb wis fre brk hv js wil ash bg gbo gvl hub rom ws "
    "eug eve hil spo tri van").split()))


def level_of(slot: int) -> str | None:
    return next((lv for lv, r in RANGES.items() if slot in r), None)


def parent_of(slot: int) -> int | None:
    lv = level_of(slot)
    return AFFILIATES[lv].index(slot) if lv else None


# ---------- permutations: new[target] = old[source] ----------
def _check(perm: dict[int, int]) -> None:
    if sorted(perm) != sorted(perm.values()):
        raise ValueError("Each club can only be in one farm system.")
    for t, s in perm.items():
        if level_of(t) is None or level_of(t) != level_of(s):
            raise ValueError("Clubs can only move within their own level.")


def _move_rows(db: LE90File, table: str, perm: dict[int, int]) -> None:
    t = db.table(table)
    n = db.structs[table].row_size
    old = {s: bytes(db.raw[t.row_offsets[s]:t.row_offsets[s] + n]) for s in perm.values()}
    for tgt, src in perm.items():
        db.raw[t.row_offsets[tgt]:t.row_offsets[tgt] + n] = old[src]


def _move_child(db: LE90File, parent: str, child: str, perm: dict[int, int]) -> None:
    p = db.table(parent)
    n = db.structs[child].row_size
    old = {}
    for s in perm.values():
        c = p.children[s].get(child)
        old[s] = (len(c.rows), bytes(db.raw[c.row_offsets[0]:c.row_offsets[0] + len(c.rows) * n])) if c and c.rows else None
    for tgt, src in perm.items():
        c = p.children[tgt].get(child)
        if not c or not c.rows or not old[src] or old[src][0] != len(c.rows):
            continue
        db.raw[c.row_offsets[0]:c.row_offsets[0] + len(c.rows) * n] = old[src][1]


def move_identities(db: LE90File, perm: dict[int, int]) -> None:
    """Club names, parks, colours and team stats move; slot league/division, rosters and coaches stay."""
    prof = db.table("D_TEAM_PROF")
    keep = {i: {f: prof.rows[i][f] for f in SLOT_FIELDS} for i in perm}
    for i in perm.values():                  # an unset park means "this slot's park": pin it so the club keeps it
        for f in ("STADIUM_LASTGEN", "STADIUM_NEXTGEN"):
            if prof.rows[i][f] == 65535 and DEFAULT_PARKS[i] != 65535:
                db.patch(prof, i, f, DEFAULT_PARKS[i])
    _move_rows(db, "D_TEAM_PROF", perm)
    prof = db.table("D_TEAM_PROF")
    for i, fields in keep.items():
        for f, v in fields.items():
            db.patch(prof, i, f, v)
    _move_child(db, "D_TEAM_PROF", "D_TEAM_COLORS", perm)
    if "D_TEAM_STATS" in db.structs:
        _move_rows(db, "D_TEAM_STATS", perm)


def move_rosters(db: LE90File, perm: dict[int, int]) -> None:
    """The players' slots, lineups and coaches move too (whole clubs, for realignment)."""
    if "D_COACH_STAFF" in db.structs:
        _move_rows(db, "D_COACH_STAFF", perm)
    _move_child(db, "D_ROSTER_HLPR", "D_LINEUP", perm)     # read children before rows change
    _move_rows(db, "D_ROSTER_HLPR", perm)


def move_players(db: LE90File, perm: dict[int, int]) -> int:
    t = db.table("PLR_PROFS")
    off = db.structs["PLR_PROFS"].by_name["SIGNED_PACK"].offset
    to = {s: t_ for t_, s in perm.items()}
    moved = 0
    for o in t.row_offsets:
        team = db.raw[o + off]
        if team in to and to[team] != team:
            db.raw[o + off] = to[team]
            moved += 1
    return moved


def move_coaches(db: LE90File, perm: dict[int, int]) -> int:
    """Each coach's team (D_COACH_PROF.TEAM in PLAYERS*.BIN) follows the staff rows that move_rosters moved, so a
    new franchise doesn't start with the staff table and the coaches disagreeing. Returns coaches moved."""
    if "D_COACH_PROF" not in db.structs:
        return 0
    t = db.table("D_COACH_PROF")
    off = db.structs["D_COACH_PROF"].by_name["TEAM"].offset
    to = {s: t_ for t_, s in perm.items()}
    moved = 0
    for o in t.row_offsets:
        team = int.from_bytes(db.raw[o + off:o + off + 2], "little")
        if team in to and to[team] != team:
            db.raw[o + off:o + off + 2] = to[team].to_bytes(2, "little")
            moved += 1
    return moved


def _logo_rx(slot: int) -> re.Pattern:
    return re.compile(r"^(logo\d)" + level_of(slot) + "_" + re.escape(CODES[slot]) + r"((?:_cc)?(?:_n)?)$")


def move_logos(folder: str, perm: dict[int, int]) -> int:
    """Every logo of each source club is shown for its target slot. Returns images moved."""
    rx = {s: _logo_rx(s) for s in perm}
    moved = 0
    for name in sorted(os.listdir(folder)):
        if not name.upper().endswith(".TEX"):
            continue
        path = os.path.join(folder, name)
        try:
            p = Pack(path)
        except (ValueError, OSError):
            continue
        by_slot = {s: {} for s in perm}                     # slot -> {(logoN, suffix): entry name}
        for n in p.entries:
            for s, r in rx.items():
                m = r.match(n)
                if m:
                    by_slot[s][m.groups()] = n
        old = {n: bytes(p.d[o + DESC.start:o + DESC.stop]) for n, o in p.entries.items()
               if any(n in d.values() for d in by_slot.values())}
        changed = False
        for tgt, src in perm.items():
            if tgt == src:
                continue
            for key, tname in by_slot[tgt].items():
                sname = by_slot[src].get(key)
                if sname:
                    o = p.entries[tname]
                    p.d[o + DESC.start:o + DESC.stop] = old[sname]
                    moved += 1
                    changed = True
        if changed:
            p.save()
    return moved


def move_uniforms(romfs: str, perm: dict[int, int]) -> int:
    up, rp = U.paths(romfs)
    if not (os.path.exists(up) and os.path.exists(rp)):
        return 0
    unis, rules = U.load(up), U.load(rp)
    to = {s: t for t, s in perm.items()}
    n = 0
    for u in unis["uniforms"]:
        if u["gameid"] in to:
            u["gameid"] = to[u["gameid"]]
            n += 1
    for r in rules["uni_rules"]:
        if r["teamid"] in to:
            r["teamid"] = to[r["teamid"]]
    rules["uni_rules"].sort(key=lambda r: r["teamid"])
    U.dump(unis, up)
    U.dump(rules, rp)
    return n


# ---------- what the app calls ----------
def _rel(romfs: str, names) -> list[tuple[str, ...]]:
    return [(*STATS, n) for n in names if os.path.exists(os.path.join(romfs, *STATS, n))]


def _art_files(romfs: str) -> list[tuple[str, ...]]:
    tex = os.path.join(romfs, *LOGO_DIR)
    return [(*LOGO_DIR, n) for n in sorted(os.listdir(tex)) if n.upper().endswith(".TEX")] if os.path.isdir(tex) else []


def systems(romfs: str) -> dict:
    """{level: [club slot for MLB slot 0..29]} as the game will set it up (always the default slots)."""
    return {lv: list(AFFILIATES[lv]) for lv in LEVELS}


def assign(romfs: str, wanted: dict) -> dict:
    """wanted: {level: {mlb slot: club slot}} (the club currently in that slot). Moves club identities so each
    MLB team's affiliate slot shows the wanted club. One backup for everything."""
    perm = {}
    for lv, picks in wanted.items():
        if lv not in AFFILIATES:
            raise ValueError(f"Unknown level {lv}")
        for mlb, club in picks.items():
            tgt = AFFILIATES[lv][int(mlb)]
            perm[tgt] = int(club)
    _check(perm)
    perm = {t: s for t, s in perm.items() if t != s}
    if not perm:
        return {"moved": 0}
    rosters = _rel(romfs, ROSTER_FILES)
    if not rosters:
        raise FileNotFoundError("The game's roster files (FRONTEND/STATS) weren't found.")
    art = _art_files(romfs)
    unis = [r for r in (U.UNIS, U.RULES) if os.path.exists(os.path.join(romfs, *r))]
    dbs = {}
    for rel in rosters:
        with open(os.path.join(romfs, *rel), "rb") as f:
            dbs[rel] = LE90File(f.read())
        move_identities(dbs[rel], perm)
    dest = gamefiles.backup(romfs, rosters + art + unis)
    for rel, db in dbs.items():
        path = os.path.join(romfs, *rel)
        with open(path + ".tmp", "wb") as f:
            f.write(db.raw)
        os.replace(path + ".tmp", path)
    out = {"moved": len(perm), "backup": dest}
    if art:
        out["logos"] = move_logos(os.path.join(romfs, *LOGO_DIR), perm)
    if unis:
        out["uniforms"] = move_uniforms(romfs, perm)
    return out


LEVEL_ORDER = ("aaa", "aa", "a")


def level_swap(romfs: str, a: int, b: int) -> dict:
    """Two minor-league clubs at different levels trade places: name, logos, colours, park and (where both have
    them) uniforms move; each slot keeps its players, parent and league. High-A clubs have no uniforms in the
    game (their games are only simulated), so when one side is High-A the uniforms stay where they are."""
    la, lb = level_of(a), level_of(b)
    if not la or not lb:
        raise ValueError("Pick two minor-league clubs.")
    if la == lb:
        raise ValueError("Those clubs are at the same level: choose the club in that team's farm system instead.")
    perm = {a: b, b: a}
    rosters = _rel(romfs, ROSTER_FILES)
    if not rosters:
        raise FileNotFoundError("The game's roster files (FRONTEND/STATS) weren't found.")
    art = _art_files(romfs)
    unis = [r for r in (U.UNIS, U.RULES) if os.path.exists(os.path.join(romfs, *r))]
    dbs = {}
    for rel in rosters:
        with open(os.path.join(romfs, *rel), "rb") as f:
            dbs[rel] = LE90File(f.read())
    prof = dbs[rosters[0]].table("D_TEAM_PROF")
    names = {i: f"{prof.rows[i]['CITY_NAME']} {prof.rows[i]['TEAM_NAME']}".strip() for i in (a, b)}
    for db in dbs.values():
        move_identities(db, perm)
    dest = gamefiles.backup(romfs, rosters + art + unis)
    for rel, db in dbs.items():
        path = os.path.join(romfs, *rel)
        with open(path + ".tmp", "wb") as f:
            f.write(db.raw)
        os.replace(path + ".tmp", path)
    out = {"a": names[a], "b": names[b], "levels": (LEVEL_NAMES[la], LEVEL_NAMES[lb]), "backup": dest}
    if art:
        out["logos"] = move_logos(os.path.join(romfs, *LOGO_DIR), perm)
    out["uniforms"] = 0
    if unis:
        up, _ = U.paths(romfs)
        have = {int(u.get("gameid", -1)) for u in U.load(up).get("uniforms", [])}
        if a in have and b in have:
            out["uniforms"] = move_uniforms(romfs, perm)
        else:
            out["uniforms"] = -1
    return out


def org_perm(a: int, b: int) -> dict[int, int]:
    """Affiliate slots of MLB teams a and b, exchanged (for realignment)."""
    perm = {}
    for lv in LEVELS:
        x, y = AFFILIATES[lv][a], AFFILIATES[lv][b]
        perm[x], perm[y] = y, x
    return perm
