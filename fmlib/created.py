"""Created players in a saved roster (a ROST... save slot), and exported players (CPLY... save slots).

A saved roster holds the whole league; its player table (D_PLR_PROFILE, 3,335 rows) ends with 25 rows kept for
players made in the game's Create a Player: rows 3310-3334, filled in order. An exported player (Create a Player's
"Free Agent Pool and Export Player") is a small save with one copy of each of that player's rows, byte for byte
what the roster holds for them. League Builder copies an export's rows into a slot of a saved roster, or makes a
new player there (a copy of a built-in game-made one with fresh details); the game then loads that roster.

Bit positions inside the profile's packed words (height, bats, throws, jersey number) are the ones Fastball Mod
Manager (987G/fastball-mod-manager, MIT) uses.

All changes are made in memory; the caller backs the roster save up, writes it and checks it reads back.
"""
from __future__ import annotations

import os
import re
import shutil
import random
import struct
import time

from . import coaches as C
from .le90 import LE90File
from .save import SaveError, SaveSlot, save_slots, slot_time

FIRST_SLOT, SLOT_COUNT = 3310, 25
SLOTS = range(FIRST_SLOT, FIRST_SLOT + SLOT_COUNT)
FREE_AGENT = 255
CUSTOM_NAME = 65533               # name id of a typed name (no announcer call)
CAREER_ROWS = 28                  # D_CAREER_STATS rows per player
POSITIONS = ("P", "C", "1B", "2B", "3B", "SS", "LF", "CF", "RF")
HANDS = ("R", "L", "S")
PACKED = {"height": (9, 7), "bats": (23, 2), "jersey": (128, 7), "jersey2": (135, 7)}   # bit, width in UNSIGNED_PACK
THROWS_BIT = 30                   # in SIGNED_PACK; its low byte is the team (255 = free agent)
ROLES = ("SP", "RP", "CP")        # SIGNED_PACK bits 21-23 for pitchers; position players have 3-5, or 7 when created
ROLE_BITS = (21, 3)
NOT_A_PITCHER = 7
# per-player tables copied on import (one row each, row index = player number)
ROW_TABLES = ("D_PLAYER_ACC", "D_PLAYER_APP", "D_PLAYER_ATTS", "D_PLAYER_STATS", "D_PITCHER_STATS",
              "D_CAREER_TOTALS")
RATINGS = {
    "RANK": "Overall", "POTENTIAL": "Potential", "CONTACT_LEFT": "Contact vs L", "CONTACT_RIGHT": "Contact vs R",
    "POWER_LEFT": "Power vs L", "POWER_RIGHT": "Power vs R", "PLATE_VISION": "Vision",
    "PLATE_DISCIPLINE": "Discipline", "BATTING_CLUTCH": "Clutch", "BUNTING_ABILITY": "Bunting",
    "DRG_BUNTING_ABLT": "Drag Bunting", "SPEED": "Speed", "BASE_STEALING": "Stealing",
    "BASERUNNING_AGG": "Baserunning Aggression", "ARM_STRENGTH": "Arm Strength", "ARM_ACCURACY": "Arm Accuracy",
    "FIELDING_ABILITY": "Fielding", "REACTION_TIME": "Reaction Left",
    "REACTION_RIGHT": "Reaction Right", "REACTION_FORWARD": "Reaction Forward", "REACTION_BACK": "Reaction Back",
    "BLOCKING": "Blocking", "DURABILITY": "Durability",
    "STAMINA": "Stamina", "PITCHING_CLUTCH": "Pitching Clutch", "HITS_PER_BF": "H/9 vs L",
    "HITS_PER_BF_RGHT": "H/9 vs R", "HR_PER_BF": "HR/9", "K_PER_BF_LEFT": "K/9 vs L", "K_PER_BF_RIGHT": "K/9 vs R",
    "BB_PER_BF": "BB/9"}
RATING_GROUPS = {
    "Hitting": ("CONTACT_LEFT", "CONTACT_RIGHT", "POWER_LEFT", "POWER_RIGHT", "PLATE_VISION", "PLATE_DISCIPLINE",
                "BATTING_CLUTCH", "BUNTING_ABILITY", "DRG_BUNTING_ABLT"),
    "Running and fielding": ("SPEED", "BASE_STEALING", "BASERUNNING_AGG", "ARM_STRENGTH", "ARM_ACCURACY",
                             "FIELDING_ABILITY", "REACTION_FORWARD", "REACTION_BACK", "REACTION_RIGHT", "REACTION_TIME",
                             "BLOCKING", "DURABILITY"),
    "Pitching": ("STAMINA", "PITCHING_CLUTCH", "HITS_PER_BF_RGHT", "HITS_PER_BF", "K_PER_BF_RIGHT", "K_PER_BF_LEFT",
                 "HR_PER_BF", "BB_PER_BF"),
    "Overall": ("RANK", "POTENTIAL")}
RATING_TOP = 125
# pitch type ids (the order Fastball Mod Manager's pitch-types mod uses; 0 four-seam, 2 curveball and 6 changeup
# confirmed against the game's player card, and 14 screwball, 16 sweeping curve, 18 vulcan change). 255 = no pitch.
PITCH_TYPES = ("Four-seam fastball", "Sinker", "Curveball", "Slider", "Slurve", "Splitter", "Changeup", "Knuckleball",
               "Two-seam fastball", "Cutter", "Circle change", "Palmball", "Forkball", "Knuckle curve", "Screwball",
               "12-6 curve", "Sweeping curve", "Sweeper", "Vulcan change")
NO_PITCH = 255
PITCH_SLOTS = 6
PITCH_FIELDS = {"velocity": "VELOCITY_%d", "control": "CCONTROL_%d", "movement": "PITCH_MOVEMENT_%d",
                "usage": "PITCH_USAGE_%d"}
# D_PROG_ATTRS (INIT_VALUES 59 bytes, CURR_VALUES 59 floats): created players' ratings, which the game uses in place
# of D_PLAYER_ATTS while the row is in use. Entry k mirrors the ATTS field with index k+3 (RANK..POP_TIME) or k+5
# (STAMINA..PITCH_USAGE_5): RANK 0, POTENTIAL 10, PITCH_USAGE_0 50 seen in saves.
HEIGHT = (60, 90)
# A player made in League Builder starts as a copy of a built-in game-made player (for everything League Builder
# doesn't edit) with these details on top; the same edits a user could make by hand.
NEW_PLAYER = {"first": "New", "last": "Player", "pos": 7}
BODIES = ("male", "female")
NEW_RATING = 50
# A male and a female player exactly as the game's Create a Player makes them (only the name typed): what new
# players and new export files start from.
BUILTIN = os.path.join(os.path.dirname(__file__), "data", "newplayer")


def _bits(v: int, start: int, width: int) -> int:
    return (v >> start) & ((1 << width) - 1)


def _put(v: int, start: int, width: int, x: int) -> int:
    mask = ((1 << width) - 1) << start
    return (v & ~mask) | (x << start)


class Players:
    """The player tables of one save (a roster, or an exported player), read once."""

    def __init__(self, db: LE90File):
        self.db = db
        self.prof = db.table("D_PLR_PROFILE")
        self.rows = {n: db.table(n) for n in ROW_TABLES}
        self.career = _Strided(db, "D_CAREER_STATS")
        self.prog = db.table("D_PROG_ATTRS") if db.blocks("D_PROG_ATTRS") else None

    # packed fields
    def _packed(self, i: int) -> int:
        return sum(w << (32 * k) for k, w in enumerate(self.prof.rows[i]["UNSIGNED_PACK"]))

    def _set_packed(self, i: int, v: int) -> None:
        words = b"".join(((v >> (32 * k)) & 0xFFFFFFFF).to_bytes(4, "little") for k in range(7))
        self.db.patch(self.prof, i, "UNSIGNED_PACK", words)

    def get(self, i: int, key: str) -> int:
        if key == "throws":
            return (self.prof.rows[i]["SIGNED_PACK"] >> THROWS_BIT) & 1
        if key == "role":
            return _bits(self.prof.rows[i]["SIGNED_PACK"], *ROLE_BITS)
        if key == "team":
            return self.prof.rows[i]["SIGNED_PACK"] & 0xFF
        return _bits(self._packed(i), *PACKED[key])

    def set(self, i: int, key: str, x: int) -> None:
        if key == "throws":
            sp = self.prof.rows[i]["SIGNED_PACK"]
            self.db.patch(self.prof, i, "SIGNED_PACK", _put(sp, THROWS_BIT, 1, x))
            return
        if key == "role":
            self.db.patch(self.prof, i, "SIGNED_PACK", _put(self.prof.rows[i]["SIGNED_PACK"], *ROLE_BITS, x))
            return
        self._set_packed(i, _put(self._packed(i), *PACKED[key], x))

    # spans of raw bytes that make up one player
    def spans(self, i: int, kids: dict | None = None) -> list[tuple[str, int, int]]:
        """(table, start, end) of every byte range holding player row i. `kids` names each table's child blocks
        (learned from a big table; an exported player's one-row tables can't teach them)."""
        kids = kids if kids is not None else self.db._kids
        out = []
        for n, t in (("D_PLR_PROFILE", self.prof), *self.rows.items()):
            out.append((n, t.row_offsets[i], _end(self.db, t, i, kids.get(n, []))))
        c = self.career
        out.append(("D_CAREER_STATS", c.at(i * CAREER_ROWS), c.at(i * CAREER_ROWS) + CAREER_ROWS * c.stride))
        return out

    def used(self, i: int) -> bool:
        r = self.prof.rows[i]
        return bool(r["FIRST_NAME"].strip() or r["LAST_NAME"].strip())

    def summary(self, i: int) -> dict:
        r, a = self.prof.rows[i], self.rows["D_PLAYER_ATTS"].rows[i]
        app = self.rows["D_PLAYER_APP"].rows[i]
        pos, role = r["POSITION"], self.get(i, "role")
        return {"first": r["FIRST_NAME"], "last": r["LAST_NAME"], "pos": pos,
                "pos_name": POSITIONS[pos] if pos < len(POSITIONS) else "?",
                "role": role if pos == 0 and role < len(ROLES) else None,      # None on a pitcher: the game shows no position
                "bats": self.get(i, "bats"), "throws": self.get(i, "throws"), "jersey": self.get(i, "jersey"),
                "height": self.get(i, "height"), "team": self.get(i, "team"),
                "ratings": {k: a[k] for k in RATINGS},
                "pitches": [{"type": a["PITCH_TYPE_%d" % n], **{k: a[f % n] for k, f in PITCH_FIELDS.items()}}
                            for n in range(PITCH_SLOTS)],
                "looks": {**{k: app[k] for k in C.LOOKS}, "FACE_HAIR_STYLE": list(app["FACE_HAIR_STYLE"]),
                          "face": {k: app["APPEAR_VALUES"][k] for k in C.FACE}}}


class _Strided:
    """A big table whose rows (with their child blocks) all have the same size, located without reading it all."""

    def __init__(self, db: LE90File, name: str):
        off, n = max(db.blocks(name), key=lambda b: b[1])
        self.first, self.count = off + 20, n
        p = self.first + db.structs[name].row_size
        while db._is_header(p) and db._name_at(p) != name:       # the row's child blocks
            st = db.structs[db._name_at(p)]
            p += 20 + int.from_bytes(db.raw[p + 16:p + 20], "little") * st.row_size
        self.stride = p - self.first

    def at(self, i: int) -> int:
        if not 0 <= i < self.count:
            raise IndexError(i)
        return self.first + i * self.stride


def _end(db: LE90File, t, i: int, kids: list[str]) -> int:
    """End of row i of table t, with its child blocks."""
    p = t.row_offsets[i] + db.structs[t.name].row_size
    for cn in kids:
        if db._name_at(p) != cn:
            break
        p += 20 + int.from_bytes(db.raw[p + 16:p + 20], "little") * db.structs[cn].row_size
    return p


def _row_end(t, i: int) -> int:
    return t.row_offsets[i + 1] if i + 1 < len(t.row_offsets) else t.end


# ---------- save slots ----------
def rosters(root: str) -> list[dict]:
    out = []
    for f in sorted(save_slots(root, "ROST"), key=slot_time, reverse=True):
        try:
            s = SaveSlot(f)
            out.append({"folder": f, "label": s.label or "Saved roster", "time": s.timestamp})
        except (SaveError, OSError, ValueError) as e:
            out.append({"folder": f, "label": os.path.basename(f), "error": str(e)})
    return out


def exports(root: str) -> list[dict]:
    out = []
    for f in sorted(save_slots(root, "CPLY"), key=slot_time, reverse=True):
        try:
            slot = SaveSlot(f)
            s = Players(slot.db).summary(0)
            out.append({"folder": f, "name": f"{s['first']} {s['last']}".strip(), "pos": s["pos_name"],
                        "time": slot.timestamp})
        except (SaveError, OSError, ValueError, KeyError) as e:
            out.append({"folder": f, "name": os.path.basename(f), "error": str(e)})
    return out


def delete_export(root: str, folder: str, backups: str) -> dict:
    """Remove one exported player, keeping a copy in `backups`. Only a CPLY folder directly in the save folder."""
    norm = lambda d: os.path.normcase(os.path.realpath(d))
    match = [e for e in exports(root) if norm(e["folder"]) == norm(folder)]
    if not match:
        raise SaveError("That isn't an exported player in your save folder.")
    backup = SaveSlot(match[0]["folder"]).backup(backups)
    shutil.rmtree(match[0]["folder"])
    return {"deleted": match[0]["name"], "backup": backup}


def open_roster(folder: str) -> SaveSlot:
    if not os.path.basename(os.path.normpath(folder)).upper().startswith("ROST"):
        raise SaveError("Pick a saved roster (a ROST... folder).")
    s = SaveSlot(folder)
    p = s.db.table("D_PLR_PROFILE")
    if len(p.rows) != FIRST_SLOT + SLOT_COUNT:
        raise SaveError(f"This roster has {len(p.rows)} players, not the {FIRST_SLOT + SLOT_COUNT} League Builder knows.")
    return s


def _builtin(body: str) -> str:
    if body not in BODIES:
        raise ValueError("A new player is male or female.")
    return os.path.join(BUILTIN, "CPLY_" + body)


def _starter(body: str) -> Players:
    """The game's own new player: look, body, stance and gear."""
    return Players(open_export(_builtin(body)).db)


def new_defaults(start: Players, pos: int) -> dict:
    """What a new player starts with on top of the game's own: a name, a position, average ratings (the game
    leaves them at 0) and the game's starting pitches at the same level."""
    pitches = [dict(pt) if pt["type"] == NO_PITCH else
               {**pt, "velocity": NEW_RATING, "control": NEW_RATING, "movement": NEW_RATING}
               for pt in start.summary(0)["pitches"]]
    return {**NEW_PLAYER, "pos": pos, "ratings": {k: NEW_RATING for k in RATINGS}, "pitches": pitches}


def new_summary(body: str, pos: int = NEW_PLAYER["pos"]) -> dict:
    """How a new player looks before any edits."""
    start = _starter(body)
    s = start.summary(0)
    d = new_defaults(start, pos)
    s.update(first=d["first"], last=d["last"], pos=pos, pos_name=POSITIONS[pos], role=0 if pos == 0 else None,
             team=FREE_AGENT, pitches=d["pitches"])
    s["ratings"].update(d["ratings"])
    return s


def load(save: SaveSlot) -> dict:
    p = Players(save.db)
    slots = []
    for i in SLOTS:
        if p.used(i):
            slots.append({"slot": i, "used": True, **p.summary(i)})
        else:
            slots.append({"slot": i, "used": False})
    return {"label": save.label, "slots": slots, "new_player": {b: new_summary(b) for b in BODIES},
            **load_meta()}


# ---------- changing ----------
def _copy_player(dst: Players, i: int, src: Players, j: int) -> None:
    """Every row of player j in src becomes player i's in dst (sizes must match)."""
    for (n, a, b), (n2, c, d) in zip(dst.spans(i), src.spans(j, dst.db._kids)):
        if b - a != d - c:
            raise SaveError(f"{n} rows differ in size between the two saves; nothing was copied.")
        dst.db.raw[a:b] = src.db.raw[c:d]


def _prog_template(p: Players, exclude: set[int]) -> bytes | None:
    """The progression row the game gives created players (taken from one already in a slot)."""
    if p.prog is None:
        return None
    for i in SLOTS:
        if i not in exclude and p.used(i):
            o = p.prog.row_offsets[i]
            return bytes(p.db.raw[o:_row_end(p.prog, i)])
    return None


def _prog_index(db: LE90File, field: str) -> int | None:
    names = [f.name for f in db.structs["D_PLAYER_ATTS"].fields]
    k = names.index(field)
    if names.index("RANK") <= k <= names.index("POP_TIME"):
        return k - names.index("RANK")
    if names.index("STAMINA") <= k <= names.index("PITCH_USAGE_5"):
        return k - names.index("STAMINA") + names.index("POP_TIME") - names.index("RANK") + 1
    return None


def _set_prog(p: Players, i: int, field: str, x: int) -> None:
    """Mirror a rating into the player's progression row, if the game uses one for them."""
    if p.prog is None:
        return
    o = p.prog.row_offsets[i]
    st = p.db.structs["D_PROG_ATTRS"]
    if not any(p.db.raw[o:o + st.row_size]):
        return                                            # not a progression player: ATTS is what the game reads
    k = _prog_index(p.db, field)
    if k is None:
        return
    init, curr = st.by_name["INIT_VALUES"], st.by_name["CURR_VALUES"]
    p.db.raw[o + init.offset + k] = min(x, 255)
    struct.pack_into("<f", p.db.raw, o + curr.offset + 4 * k, float(x))


def _edit_pitches(p: Players, i: int, pitches: list) -> None:
    """The whole repertoire at once: up to 6 pitches in order, each a type with velocity, control, break and usage."""
    if not isinstance(pitches, list) or len(pitches) != PITCH_SLOTS:
        raise ValueError("Pitches come as six slots.")
    types, seen_none = [], False
    for n, pt in enumerate(pitches):
        t = C._int(pt.get("type", NO_PITCH), 0, NO_PITCH, "Pitch type")
        if t != NO_PITCH and t >= len(PITCH_TYPES):
            raise ValueError(f"Pitch type {t} isn't one League Builder knows.")
        if t != NO_PITCH and seen_none:
            raise ValueError("Pitches have to be listed without gaps.")
        if t != NO_PITCH and t in types:
            raise ValueError(f"{PITCH_TYPES[t]} is listed twice.")
        seen_none |= t == NO_PITCH
        types.append(t)
    used = [n for n, t in enumerate(types) if t != NO_PITCH]
    if used and sum(C._int(pitches[n].get("usage", 0), 0, 100, "Usage") for n in used) != 100:
        raise ValueError("Pitch usage has to add up to 100%.")
    a = p.rows["D_PLAYER_ATTS"]
    for n, t in enumerate(types):
        p.db.patch(a, i, "PITCH_TYPE_%d" % n, t)
        for k, f in PITCH_FIELDS.items():
            top = 100 if k == "usage" else RATING_TOP
            x = 0 if t == NO_PITCH else C._int(pitches[n].get(k, 0), 0, top, k.title())
            p.db.patch(a, i, f % n, x)
            _set_prog(p, i, f % n, x)


def _edit(p: Players, i: int, e: dict) -> list[str]:
    done = []
    for k, v in e.items():
        if k in ("first", "last"):
            v = str(v).strip()
            if not v:
                raise ValueError("A player needs a first and last name.")
            try:
                b = v.encode("latin-1")
            except UnicodeEncodeError:
                raise ValueError(f"{v!r}: names can only use Western European letters.") from None
            if len(b) > 15:
                raise ValueError(f"{v!r} is too long (15 letters at most).")
            f = "FIRST_NAME" if k == "first" else "LAST_NAME"
            p.db.patch(p.prof, i, f, v)
            p.db.patch(p.prof, i, f + "_ID", CUSTOM_NAME)
        elif k == "pos":
            p.db.patch(p.prof, i, "POSITION", C._int(v, 0, len(POSITIONS) - 1, "Position"))
        elif k == "role":
            C._int(v, 0, len(ROLES) - 1, "Role")           # set below, once the position is known
        elif k == "bats":
            p.set(i, "bats", C._int(v, 0, 2, "Bats"))
        elif k == "throws":
            p.set(i, "throws", C._int(v, 0, 1, "Throws"))
        elif k == "jersey":
            n = C._int(v, 0, 99, "Number")
            p.set(i, "jersey", n)
            p.set(i, "jersey2", n)
        elif k == "height":
            p.set(i, "height", C._int(v, *HEIGHT, "Height"))
        elif k == "ratings":
            for r, x in v.items():
                if r not in RATINGS:
                    raise ValueError(f"Unknown rating: {r}")
                x = C._int(x, 0, RATING_TOP, RATINGS[r])
                p.db.patch(p.rows["D_PLAYER_ATTS"], i, r, x)
                _set_prog(p, i, r, x)
        elif k == "pitches":
            _edit_pitches(p, i, v)
        elif k == "looks":
            C.edit_looks(p.db, p.rows["D_PLAYER_APP"], i, v)
        else:
            raise ValueError(f"Unknown player detail: {k}")
        done.append(k)
    if "pos" in e or "role" in e:                          # a pitcher needs a role, and only a pitcher has one
        if p.prof.rows[i]["POSITION"] != 0:
            if p.get(i, "role") < len(ROLES):
                p.set(i, "role", NOT_A_PITCHER)
        elif "role" in e:
            p.set(i, "role", e["role"])
        elif p.get(i, "role") >= len(ROLES):
            p.set(i, "role", 0)
    return done


def apply(save: SaveSlot, plan: dict) -> dict:
    """plan = {"clear": [slot], "imports": {slot: export folder}, "new": [slot], "edits": {slot: {field: value,
    "ratings": {...}, "looks": {...}}}}. "bodies": {slot: "male"|"female"} says which built-in player
    each new one is a copy of (male if not said); new_defaults() and then the edits go on top. Validates everything on a scratch copy first,
    then changes the save in memory."""
    clear = [C._int(x, FIRST_SLOT, FIRST_SLOT + SLOT_COUNT - 1, "Slot") for x in plan.get("clear") or []]
    new = sorted({C._int(x, FIRST_SLOT, FIRST_SLOT + SLOT_COUNT - 1, "Slot") for x in plan.get("new") or []})
    imports = {C._int(k, FIRST_SLOT, FIRST_SLOT + SLOT_COUNT - 1, "Slot"): v for k, v in (plan.get("imports") or {}).items()}
    edits = {C._int(k, FIRST_SLOT, FIRST_SLOT + SLOT_COUNT - 1, "Slot"): v for k, v in (plan.get("edits") or {}).items()}
    if set(clear) & set(imports):
        raise ValueError("A slot can't be emptied and filled at once.")
    if set(new) & set(imports):
        raise ValueError("A new player needs a slot that isn't being filled.")
    replaced = set(new) & set(clear)       # emptied, then given a new player: the new one simply takes their place
    clear = [i for i in clear if i not in replaced]
    p = Players(save.db)
    if any(p.used(i) for i in new if i not in replaced):
        raise ValueError("A new player needs an empty slot.")
    for i in set(clear) | set(imports) | replaced:
        if p.used(i) and p.get(i, "team") != FREE_AGENT:
            raise ValueError(f"{p.prof.rows[i]['FIRST_NAME']} {p.prof.rows[i]['LAST_NAME']} is on a team: "
                             "release them to free agency in the game before replacing them here.")
    blank = next((i for i in reversed(SLOTS) if not p.used(i) and i not in imports and i not in new), None)
    if clear and blank is None:
        raise ValueError("There's no empty slot left to copy an empty player from.")
    sources = {}
    for i, f in imports.items():
        try:
            src = Players(SaveSlot(f).db)
        except (OSError, KeyError) as e:
            raise SaveError(f"Couldn't read that exported player ({e}).") from None
        if len(src.prof.rows) != 1:
            raise SaveError("That save isn't an exported player.")
        sources[i] = (src, 0)
    starts = {}
    for i in new:
        pos = C._int((edits.get(i) or {}).get("pos", NEW_PLAYER["pos"]), 0, len(POSITIONS) - 1, "Position")
        bodies = {int(k): v for k, v in (plan.get("bodies") or {}).items()}
        starts[i] = (_starter(bodies.get(i, "male")), pos)
        sources[i] = (starts[i][0], 0)
    for i in edits:
        if not (p.used(i) or i in imports or i in new):
            raise ValueError("Make or import a player in that slot before editing them.")
        if i in clear:
            raise ValueError("A slot being emptied can't be edited.")

    def run(q: Players) -> dict:
        prog = _prog_template(q, set(clear) | set(sources))
        for i in clear:
            _copy_player(q, i, q, blank)
            if q.prog is not None:
                a, b = q.prog.row_offsets[blank], _row_end(q.prog, blank)
                o = q.prog.row_offsets[i]
                q.db.raw[o:o + b - a] = q.db.raw[a:b]
        for i, (src, j) in sources.items():
            _copy_player(q, i, src, j)
        if clear or sources:
            q = Players(q.db)                                 # rows were copied under the old reading: read again
        for i in clear:
            q.db.patch(q.prof, i, "DATABASE_INDEX", i)
        for i in sources:
            q.db.patch(q.prof, i, "DATABASE_INDEX", i)
            sp = q.prof.rows[i]["SIGNED_PACK"]
            q.db.patch(q.prof, i, "SIGNED_PACK", (sp & ~0xFF) | FREE_AGENT)     # arrives as a free agent
            if prog is None and q.prog is not None and i in replaced:
                o = q.prog.row_offsets[i]                         # nothing to copy: don't keep the old player's
                q.db.raw[o:_row_end(q.prog, i)] = bytes(_row_end(q.prog, i) - o)
            if prog is not None and q.prog is not None:
                o = q.prog.row_offsets[i]
                if len(prog) == _row_end(q.prog, i) - o:
                    q.db.raw[o:o + len(prog)] = prog
                    a = q.rows["D_PLAYER_ATTS"].rows[i]           # then their own ratings, as the game keeps them
                    for f in q.db.structs["D_PLAYER_ATTS"].fields:
                        if _prog_index(q.db, f.name) is not None and isinstance(a[f.name], int):
                            _set_prog(q, i, f.name, a[f.name])
        for i in new:
            _edit(q, i, new_defaults(*starts[i]))
        changed = {i: _edit(q, i, e) for i, e in edits.items()}
        return changed

    probe = LE90File(bytes(save.db.raw))
    run(Players(probe))                                       # any bad value stops here, before the save changes
    run(Players(save.db))
    p = Players(save.db)
    name = lambda i: f"{p.prof.rows[i]['FIRST_NAME']} {p.prof.rows[i]['LAST_NAME']}".strip()
    return {"imported": [name(i) for i in sorted(imports)], "cleared": len(clear), "created": [name(i) for i in new],
            "edited": [name(i) for i in sorted(set(edits) - set(new))]}


# ---------- exported players (the game's Import Player reads these) ----------
def open_export(folder: str) -> SaveSlot:
    if not os.path.basename(os.path.normpath(folder)).upper().startswith("CPLY"):
        raise SaveError("Pick an exported player (a CPLY... folder).")
    s = SaveSlot(folder)
    if len(s.db.table("D_PLR_PROFILE").rows) != 1:
        raise SaveError("That save isn't an exported player.")
    return s


def load_export(save: SaveSlot) -> dict:
    p = Players(save.db)
    meta = {k: v for k, v in load_meta().items()}
    return {"label": save.label, "player": p.summary(0), **meta}


def load_meta() -> dict:
    return {"positions": POSITIONS, "hands": HANDS, "roles": ROLES, "ratings": RATINGS, "rating_groups": RATING_GROUPS,
            "rating_top": RATING_TOP, "height": HEIGHT, "pitch_types": PITCH_TYPES, "no_pitch": NO_PITCH,
            "looks": {k: list(v) for k, v in C.LOOKS.items()}, "face": {i: list(v) for i, v in C.FACE.items()}}


def apply_export(save: SaveSlot, edits: dict) -> dict:
    """Edit the one player of an exported-player save, in memory (checked on a scratch copy first)."""
    _edit(Players(LE90File(bytes(save.db.raw))), 0, edits)
    _edit(Players(save.db), 0, edits)
    r = save.db.table("D_PLR_PROFILE").rows[0]
    return {"edited": f"{r['FIRST_NAME']} {r['LAST_NAME']}".strip()}


def export_slot(roster: SaveSlot, slot: int, root: str, label: str = "") -> str:
    """Write the player in a roster slot out as a new exported player in the save folder `root`. Returns the new
    folder."""
    p = Players(roster.db)
    if slot not in SLOTS or not p.used(slot):
        raise ValueError("Pick a created player to export.")
    t = open_export(_builtin("male"))                   # only the file's container: every row is replaced
    _copy_player(Players(t.db), 0, p, slot)           # roster rows -> the export's rows (same sizes)
    name = f"{p.prof.rows[slot]['FIRST_NAME']} {p.prof.rows[slot]['LAST_NAME']}".strip()
    out = _write_export(t, root, label or name)
    if Players(open_export(out).db).summary(0)["first"] != p.summary(slot)["first"]:
        raise SaveError("The new export didn't read back as written.")
    return out


def _is_ps5_saves(folder: str) -> bool:
    up, name = os.path.split(os.path.normpath(folder))
    return name.lower() == "savedata" and os.path.basename(up).lower() == "_sd"


def player_folder(root: str) -> str:
    """The folder the game keeps its saves in: <profile>/save/<32 hex digits>, or _sd/savedata on the PS5 version.
    `root` may be that folder or one above it. A save anywhere else is invisible to the game."""
    root = os.path.normpath(root)
    for rel in ((), ("savedata",), ("_sd", "savedata"), ("game", "_sd", "savedata")):
        d = os.path.join(root, *rel)
        if _is_ps5_saves(d) and os.path.isdir(d):
            return d
    is_id = lambda d: re.fullmatch(r"[0-9a-fA-F]{32}", os.path.basename(d)) is not None
    if is_id(root):
        return root
    found = []
    for dp, dn, _ in os.walk(root):
        found += [os.path.join(dp, d) for d in dn if is_id(d)]
        dn[:] = [] if dp.count(os.sep) - root.count(os.sep) >= 2 else [d for d in dn if not is_id(d)]
    if not found:
        raise SaveError("The game hasn't made its save folder yet. Start the game once, close it, then try again.")
    for d in found:                                          # more than one: account.uid names the one in use
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(d)), "account.uid"), "rb") as f:
                uid = f.read(16)
        except OSError:
            continue
        if os.path.basename(d).lower() == uid[::-1].hex():
            return d
    newest = lambda d: max([os.path.getmtime(d)] + [e.stat().st_mtime for e in os.scandir(d)])
    return max(found, key=newest)


def _write_export(t: SaveSlot, root: str, label: str) -> str:
    """Save an export's data as a new CPLY folder in the save folder."""
    info = bytearray(t.info)
    info[0:128] = label[:60].encode("latin-1", "replace").ljust(128, b"\0")
    info[0x80:0x84] = int(time.time()).to_bytes(4, "little")
    t.info = info
    t.ps5 = _is_ps5_saves(root)
    while True:
        out = os.path.join(root, "CPLY00000000%08X" % random.getrandbits(32))
        if not os.path.exists(out):
            break
    t.write(out)
    return out


def new_export(root: str, body: str, edits: dict) -> dict:
    """A new player written straight to an exported-player file, for the game's Import Player: no saved roster
    needed. Starts like a new player in a slot."""
    pos = C._int((edits or {}).get("pos", NEW_PLAYER["pos"]), 0, len(POSITIONS) - 1, "Position")
    t = open_export(_builtin(body))
    start = _starter(body)
    q = Players(t.db)
    _edit(q, 0, new_defaults(start, pos))             # in memory: a bad value stops here, nothing is written
    _edit(q, 0, edits or {})
    r = Players(t.db).prof.rows[0]
    name = f"{r['FIRST_NAME']} {r['LAST_NAME']}".strip()
    out = _write_export(t, player_folder(root), name)
    if bytes(open_export(out).db.raw) != bytes(t.db.raw):
        raise SaveError("The new export didn't read back as written.")
    return {"folder": out, "name": name}
