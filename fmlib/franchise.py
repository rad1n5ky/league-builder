"""Changes to a franchise already under way, made between seasons.

The safe point is spring training with no games played (the game's MODESTATE 2, every Major League team on 0
games): the season tables are empty, last season has moved into the history tables, and the schedule is the same
slot-keyed template every year. Two operations:

relocate(save, romfs)
    Copies each team's identity (city, name, abbreviation, map position, broadcast ids, home park) from the game's
    roster files into the franchise, the way a new franchise takes them. Covers renames and relocations, club swaps
    and farm-system changes, which only move identities between slots. Team history stays with the slot, as in a
    real relocation.

realign(save, a, b)
    Moves two Major League teams, with their farm systems, between slots inside the franchise: identity, players
    and contracts, lineups, coaches, scouts, finances, draft position, free-agent lists, records and history.
    The schedule and divisions stay with the slots, so each team plays its new slot's schedule.

Both edit the save in memory; the caller backs it up and writes it.
"""
from __future__ import annotations

from . import farm
from .le90 import LE90File
from .parks import DEFAULT_PARKS
from .save import FranchiseSave, SaveError

SPRING_TRAINING = 2
NONE = 65535
SLOT_FIELDS = ("LEAGUE_INX", "DIVISION_INX", "TEAM_INX")
IDENTITY = ("CITY_NAME", "TEAM_NAME", "SHORT_NAME", "LONGITUDE", "DATA_8_BIT", "CUSTOM_TYPE",
            "AUDIO_LOCATION", "AUDIO_NAME", "YEAR_EDITED")



# ---------- reading the franchise part of the save ----------
def _franchise_start(db: LE90File) -> int:
    return db.parts[-1][0]


def _blocks(db: LE90File, name: str) -> list[tuple[int, int]]:
    start = _franchise_start(db)
    return sorted((o, n) for o, n in db.blocks(name) if o >= start)


def _table(db: LE90File, name: str):
    found = _blocks(db, name)
    if not found:
        raise SaveError(f"The franchise has no {name} table.")
    return db.read(max(found, key=lambda b: b[1])[0])


def phase(save: FranchiseSave) -> dict:
    db = save.db
    g = db.table("D_GAME_OPTIONS").rows[0]
    games = sum(r["GAMES"] for r in _table(db, "D_TEAM_STATS").rows[:30])
    return {"mode": g.get("MODESTATE"), "games": games, "user": g.get("CURRENTTEAM"),
            "ready": g.get("MODESTATE") == SPRING_TRAINING and games == 0}


def require_between_seasons(save: FranchiseSave) -> None:
    p = phase(save)
    if not p["ready"]:
        raise SaveError("This franchise isn't between seasons. Sim to spring training of the next season (before "
                        "any games), save, close the game, then try again.")


# ---------- relocate ----------
def _park(roster_value: int, slot: int) -> int:
    return roster_value if roster_value != NONE else DEFAULT_PARKS[slot]


def _ident(row: dict) -> tuple[str, str]:
    return (row["CITY_NAME"].strip(), row["TEAM_NAME"].strip())


def relocate(save: FranchiseSave, roster_db: LE90File) -> list[dict]:
    """Make the franchise's teams match the roster file. Returns what changed, team by team."""
    db = save.db
    mine, theirs = _table(db, "D_TEAM_PROF"), roster_db.table("D_TEAM_PROF")
    moved = [(i, j) for i in range(30) for j in range(30)
             if i != j and _ident(theirs.rows[i]) == _ident(mine.rows[j]) and _ident(mine.rows[i]) != _ident(theirs.rows[i])]
    if moved:
        i, j = moved[0]
        raise SaveError(f"The {mine.rows[j]['CITY_NAME']} {mine.rows[j]['TEAM_NAME']} are in another division in the "
                        "game files than in this franchise. Realign a franchise with it picked in the franchise bar, "
                        "which moves the players too.")
    changes = []
    for i in range(min(len(mine.rows), len(theirs.rows))):
        want = {f: theirs.rows[i][f] for f in IDENTITY if f in theirs.rows[i]}
        park = _park(theirs.rows[i]["STADIUM_NEXTGEN"], i)
        if park != NONE:
            want["STADIUM_LASTGEN"] = want["STADIUM_NEXTGEN"] = park
        diff = {f: v for f, v in want.items() if mine.rows[i].get(f) != v}
        if not diff:
            continue
        before = f"{mine.rows[i]['CITY_NAME']} {mine.rows[i]['TEAM_NAME']}".strip()
        old_park = mine.rows[i]["STADIUM_NEXTGEN"]
        for f, v in diff.items():
            db.patch(mine, i, f, v)
        changes.append({"slot": i, "before": before,
                        "after": f"{mine.rows[i]['CITY_NAME']} {mine.rows[i]['TEAM_NAME']}".strip(),
                        "park": (old_park, park) if "STADIUM_NEXTGEN" in diff else None})
    return changes


# ---------- realign ----------
def _swap_regions(raw: bytearray, regions: list[tuple[int, int]], perm: dict[int, int]) -> None:
    """regions[i] = (start, end) of item i; new item t = old item perm[t]. Regions being moved must be equal sizes."""
    old = {s: bytes(raw[regions[s][0]:regions[s][1]]) for s in perm.values()}
    for t, s in perm.items():
        a, b = regions[t]
        if b - a != len(old[s]):
            raise SaveError("Two teams' records have different sizes; the franchise wasn't changed.")
    for t, s in perm.items():
        a, b = regions[t]
        raw[a:b] = old[s]


def _row_regions(t) -> list[tuple[int, int]]:
    """Each row with its child tables."""
    ends = t.row_offsets[1:] + [t.end]
    return list(zip(t.row_offsets, ends))


def _permute_rows(db: LE90File, name: str, perm: dict[int, int], per: int = 1) -> None:
    """Rows (with their children) belong to slots; `per` rows per slot, slot-major."""
    t = _table(db, name)
    regions = _row_regions(t)
    n = len(regions) // per
    p = {t_: s for t_, s in perm.items() if t_ < n and s < n}
    if per == 1:
        _swap_regions(db.raw, regions, p)
    else:
        grouped = [(regions[k * per][0], regions[k * per + per - 1][1]) for k in range(n)]
        _swap_regions(db.raw, grouped, p)


def _field_spots(db: LE90File, name: str, field: str):
    st = db.structs[name]
    f = st.by_name[field]
    for off, _ in _blocks(db, name):
        t = db.read(off)
        for o in t.row_offsets:
            yield o + f.offset, f


def _remap_field(db: LE90File, name: str, field: str, to: dict[int, int], width: int | None = None) -> int:
    """Team numbers stored in a field, changed to where each team now is."""
    if name not in db.structs:
        return 0
    n = 0
    for o, f in _field_spots(db, name, field):
        w = width or f.elem
        for k in range(f.count):
            p = o + k * f.elem
            v = int.from_bytes(db.raw[p:p + w], "little")
            if v in to and to[v] != v:
                db.raw[p:p + w] = to[v].to_bytes(w, "little")
                n += 1
    return n


def _permute_array(db: LE90File, name: str, field: str, perm: dict[int, int], per: int = 1, teams: int = 30) -> None:
    """A field holding one value per team (or `per` values per team, team-major) in each row."""
    if name not in db.structs:
        return
    f = db.structs[name].by_name[field]
    if f.count != teams * per:
        raise SaveError(f"{name}.{field} isn't laid out per team.")
    size = f.elem * per
    p = {t: s for t, s in perm.items() if t < teams and s < teams}
    for o, _ in _field_spots(db, name, field):
        regions = [(o + k * size, o + (k + 1) * size) for k in range(teams)]
        _swap_regions(db.raw, regions, p)


def _team_blocks(db: LE90File, name: str, rows: int, perm: dict[int, int]) -> None:
    """A table stored as one block per team (team order), each `rows` long."""
    found = [(o, n) for o, n in _blocks(db, name) if n == rows]
    if len(found) != 30:
        return
    size = 20 + rows * db.structs[name].row_size
    regions = [(o, o + size) for o, _ in found]
    _swap_regions(db.raw, regions, {t: s for t, s in perm.items() if t < 30 and s < 30})


def realign(save: FranchiseSave, a: int, b: int) -> dict:
    """Exchange Major League teams a and b, with their farm systems, everywhere in the franchise."""
    if not (0 <= a < 30 and 0 <= b < 30) or a == b:
        raise ValueError("Pick two different Major League teams.")
    db = save.db
    perm = {a: b, b: a} | farm.org_perm(a, b)          # new slot t holds what was in slot perm[t]
    to = {s: t for t, s in perm.items()}               # a team in slot s moves to slot to[s]
    prof = _table(db, "D_TEAM_PROF")
    names = {i: f"{prof.rows[i]['CITY_NAME']} {prof.rows[i]['TEAM_NAME']}".strip() for i in (a, b)}
    keep = {i: {f: prof.rows[i][f] for f in SLOT_FIELDS} for i in perm}

    # rows that belong to a slot (154 slots), with their children
    for name in ("D_TEAM_PROF", "D_TEAM_STATS", "D_ROSTER_HLPR", "D_COACH_STAFF", "D_SEASON_INFO"):
        _permute_rows(db, name, perm)
    prof = _table(db, "D_TEAM_PROF")
    for i, fields in keep.items():
        for f, v in fields.items():
            db.patch(prof, i, f, v)
    # rows that belong to a Major League team
    for name, per in (("D_PREV_TEAM_STAT", 1), ("D_DRAFTPICKLIST", 1), ("D_TEAM_NEEDS", 1), ("D_SCOUT_INFO", 1),
                      ("D_TEAM_RECORD", 20)):
        _permute_rows(db, name, perm, per)
    _team_blocks(db, "D_FREE_AGENTS", 150, perm)
    # values kept per team inside league-wide rows
    for name, fields in (("D_STRATEGIES", (("STRATEGIES", 1), ("BUDGET", 1), ("BANK", 1), ("CASH_FLOW", 1),
                                           ("INITIAL_BUDGET", 1), ("PENALTIES", 10), ("BGT_TRANSACTIONS", 7),
                                           ("CBT_VIOLATIONS", 1), ("FA_OPP_USED", 1))),
                         ("D_TEAM_ACHIEV", (("NUM_ACHIEVMENTS", 11), ("TEAM_AVG", 1), ("TEAM_ERA", 1),
                                            ("SEAS_END_AVG", 1), ("SEAS_END_ERA", 1), ("PLACE_FINISHED", 1))),
                         ("D_FRANCHISERANKS", (("FARMSYSTEMS", 1), ("OPENING_DAY", 1))),
                         ("D_ROSTERCHANGES", (("CHANGES_PLAYER", 15), ("CHANGES_TYPE", 15), ("NUM_CHANGES", 1))),
                         ("D_AMATUER_PLAYER", (("SCOUTED_VALUE", 1), ("INTEREST_LEVEL", 1), ("SCOUTED_CERT", 1),
                                               ("PERCEIVED_OFFSET", 1), ("PERCEIVED_RANGE", 1),
                                               ("PREV_BB_TARGET", 1)))):
        for field, per in fields:
            _permute_array(db, name, field, perm, per)
    # team numbers stored as values
    moved = 0
    for name, field, width in (("D_PLR_PROFILE", "SIGNED_PACK", 1), ("D_SCOUT", "TEAM", None),
                               ("D_SCOUT_INFO", "TEAM", None), ("D_POM_STRUCT", "TEAM", None),
                               ("D_COACH_PROF", "TEAM", None), ("D_COACH_DATA", "LAST_TEAM", None),
                               ("D_COACH_CT_OFFER", "TEAM", None), ("D_CONTRACT_OFFER", "TEAM", None),
                               ("D_OFFSEASON_PD", "PREV_ORG", None), ("D_CAREER_STATS", "ORG", None),
                               ("D_PLAYER_TRANS", "TEAM", None), ("D_TRADE_TRANS", "TEAM1", None),
                               ("D_TRADE_TRANS", "TEAM2", None), ("D_PLAYOFF_ROUND", "TEAM1", None),
                               ("D_PLAYOFF_ROUND", "TEAM2", None), ("D_PLAYOFF_ROUND", "WINNER", None),
                               ("D_ALL_STAR_INFO", "HOST", None), ("D_DRAFT_DATA", "DRAFT_ORDER", None),
                               ("D_DRAFT_DATA", "COMP_PICKS", None), ("D_DRAFT_DATA", "PPI_PICKS", None)):
        n = _remap_field(db, name, field, to, width)
        if name == "D_PLR_PROFILE":
            moved = n
    for f in ("WS_WINNER", "WS_LOSER", "BT_WINNER", "BT_LOSER", "SL_WINNER", "SL_LOSER", "EL_WINNER", "EL_LOSER",
              "TL_WINNER", "TL_LOSER"):
        _remap_field(db, "D_SEASON_NEWS", f, to)
    _game_options(db, to)
    return {"a": names[a], "b": names[b], "players": moved}


def _game_options(db: LE90File, to: dict[int, int]) -> None:
    """Which team you control (and the last game's teams) follow the teams."""
    for off, _ in db.blocks("D_GAME_OPTIONS"):
        t = db.read(off)
        for i, row in enumerate(t.rows):
            for f in ("CURRENTTEAM", "VIEWEDORG", "HOMETEAM", "AWAYTEAM"):
                if f in row and row[f] in to:
                    db.patch(t, i, f, to[row[f]])
            if "USER_TEAM_FLAGS" in row:
                flags, new = row["USER_TEAM_FLAGS"], 0
                for bit in range(32):
                    if flags >> bit & 1:
                        new |= 1 << to.get(bit, bit)
                db.patch(t, i, "USER_TEAM_FLAGS", new)


def relabel(save: FranchiseSave, before: dict[int, str]) -> None:
    """The save's name starts with your team's nickname; keep it right after a change (the game rewrites it too)."""
    label = save.label
    team = phase(save)["user"]
    prof = _table(save.db, "D_TEAM_PROF")
    if team is None or team >= 30:
        return
    now = prof.rows[team]["TEAM_NAME"].strip()
    for old in before.values():
        if old and label.startswith(old + " ") and old != now:
            new = (now + label[len(old):]).encode("latin-1")[:127]
            save.info[:128] = new + b"\0" * (128 - len(new))
            return


def nicknames(save: FranchiseSave) -> dict[int, str]:
    prof = _table(save.db, "D_TEAM_PROF")
    return {i: prof.rows[i]["TEAM_NAME"].strip() for i in range(30)}


def teams(save: FranchiseSave) -> list[str]:
    prof = _table(save.db, "D_TEAM_PROF")
    return [f"{r['CITY_NAME']} {r['TEAM_NAME']}".strip() for r in prof.rows]


def struct_check(save: FranchiseSave) -> None:
    """Refuse saves whose layout doesn't match what was mapped (another game version)."""
    db = save.db
    need = {"D_TEAM_PROF": 154, "D_ROSTER_HLPR": 154, "D_TEAM_STATS": 154, "D_SEASON_INFO": 95,
            "D_TEAM_RECORD": 600, "D_PREV_TEAM_STAT": 30, "D_PLR_PROFILE": None}
    for name, rows in need.items():
        found = _blocks(db, name)
        if not found or (rows and max(n for _, n in found) != rows):
            raise SaveError(f"This franchise's {name} table isn't laid out as expected; it wasn't changed.")
