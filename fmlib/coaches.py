"""Coaching staffs in a franchise save: the six coaches of each Major League team and the unemployed pool.

Tables (in the franchise part of the save, see docs/FORMATS.md):
    D_COACH_PROF    one row per coach (720); row index == COACH_NUM. Children: D_PLAYER_ACC, D_PLAYER_APP (the same
                    appearance block players use). TEAM is the team slot, 65535 for an unemployed coach.
    D_COACH_STAFF   one row per team slot (154); COACH_NUMS = 6 x u16, each COACH_NUM + 1 (0 = empty), in role order
                    Manager, Hitting, Pitching, First base, Third base, Farm director.

Abilities: four groups of four (ability id, modifier -3..+3). Each group draws on its own ids; the manager group on any.

All changes are made in memory; the caller backs the save up, writes it and checks it reads back.
"""
from __future__ import annotations

import struct

from . import farm
from . import franchise as FR
from .save import FranchiseSave, SaveError

FREE = 65535
ROLES = ("Manager", "Hitting coach", "Pitching coach", "First base coach", "Third base coach", "Farm director")
GROUPS = ("BATTING", "PITCHING", "MISC", "MANAGER")
GROUP_IDS = {"BATTING": (5, 6, 7, 8, 9, 59, 60), "PITCHING": (24, 25, 28, 31, 57, 58, 61, 62),
             "MISC": (11, 12, 13, 15, 16, 17, 22, 63)}
GROUP_IDS["MANAGER"] = tuple(sorted(GROUP_IDS["BATTING"] + GROUP_IDS["PITCHING"] + GROUP_IDS["MISC"]))
# from the game's staff screen, which shows each coach's own group (the manager's MANAGER group, a hitting coach's
# BATTING, a pitching coach's PITCHING, base coaches' MISC) in stored order
ABILITY_NAMES = {5: "Clutch", 6: "Bunting", 7: "Drag Bunting", 8: "Plate Vision", 9: "Plate Discipline",
                 59: "Power", 60: "Contact",
                 24: "Stamina", 25: "Pitching Clutch", 28: "HR/9", 31: "Control", 57: "Velocity", 58: "Break",
                 61: "H/9", 62: "K/9",
                 11: "Durability", 12: "Speed", 13: "Stealing", 15: "Arm Strength", 16: "Arm Accuracy",
                 17: "Fielding", 22: "Blocking", 63: "Reaction"}
MODS = (-3, -2, -1, 1, 2, 3)

# editable coach fields: (min, max)
TEXT = {"FIRST_NAME": 15, "LAST_NAME": 15}
NUMBERS = {"JERSEY_NUM": (0, 99), "AGE": (25, 90), "EXPERIENCE": (0, 60), "HEIGHT": (60, 90), "WEIGHT": (120, 350),
           "SALARY_VAL": (0, 50_000_000), "YRS_REMAINING": (1, 10), "CAREER_WINS": (0, 9999),
           "CAREER_LOSSES": (0, 9999), "PLAYOFF_APP": (0, 99), "DIV_SERIES_VIC": (0, 99), "CHAMP_SERIES_VIC": (0, 99),
           "WRLD_SERIES_VIC": (0, 99)}
CONTRACT = ("SALARY_VAL", "YRS_REMAINING")
# appearance (D_PLAYER_APP): (min, max)
LOOKS = {"HAIR_STYLE": (0, 136), "HEAD_SHAPE": (0, 255), "SKIN_U": (0, 255), "SKIN_V": (0, 255),
         "HAIR_COLOR_U": (0, 255), "HAIR_COLOR_V": (0, 255), "BROW_COLOR_U": (0, 255), "BROW_COLOR_V": (0, 255),
         "FACIAL_H_COLOR_U": (0, 255), "FACIAL_H_COLOR_V": (0, 255), "WEIGHT_ADJUST": (0, 255),
         "HEAD_SCALE": (0, 255), "NECK_SCALE": (0, 255), "SHOULDERS_SCALE": (0, 255), "SPINE_SCALE": (0, 255),
         "ARMS_SCALE": (0, 255), "HIPS_SCALE": (0, 255), "THIGHS_SCALE": (0, 255)}
for _k in ("HAIR_COLOR_V", "BROW_COLOR_V", "FACIAL_H_COLOR_V"):
    LOOKS[_k] = (16, 255)       # rows 0-15 of the game's hair palette are a rainbow strip (bright red, green...); black is 2/20
FACIAL_HAIR = (0, 255)
GENERATED = 1                   # COACH_FLAGS: set = the face is drawn from the looks; clear = the coach's real, scanned face
UNSET = 255                     # a face slider the coach doesn't use
# face sliders (APPEAR_VALUES index: (group, name)), from docs/face-slider-map
FACE = {}
for _i, _n in enumerate((
        "Head Size", "Head Scale Width", "Head Scale Height", "Head Point Low", "Head Point High", "Crown Height",
        "Forehead Shape Height", "Forehead Shape Depth", "Hairline Height", "Hairline Depth", "Temple Depth",
        "Dome Height", "Dome Depth", "Back Head Height", "Back Head Depth", "Face Position")):
    FACE[34 + _i] = ("Head", _n)
for _i, _n in enumerate(("Cheek Definition", "Cheekbone Height", "Fat", "Fat Protrusion", "Cheekbone")):
    FACE[50 + _i] = ("Face", _n)
for _i, _n in enumerate(("Eye Region Depth", "Eye Region Height", "Eye Position Horizontal", "Eye Position Vertical",
                         "Eye Depth", "Eyelid Depth", "Bottom Eyelid Width", "Bottom Eyelid Height",
                         "Eye Detail Squint", "Eye Detail Rotation")):
    FACE[56 + _i] = ("Eyes", _n)
for _i, _n in enumerate(("Brow Bend Outer", "Brow Bend Inner", "Brow Position Horizontal", "Brow Position Vertical",
                         "Brow Shape Bone Width", "Brow Shape Brow Width", "Bone Position Height",
                         "Bone Position Depth", "Brow Detail Depth", "Brow Detail Thickness", "Outer Flesh")):
    FACE[66 + _i] = ("Eyebrows", _n)
for _i, _n in enumerate(("Position Depth", "Position Height", "Tip1 Vertical", "Tip1 Beak", "Tip2 Depth",
                         "Tip2 Roundness", "Bottom Height", "Bottom Width", "Width Middle", "Width Upper",
                         "Bump Height", "Bump Depth", "Size Height", "Size Bridge Width", "Bridge Upper",
                         "Bridge Lower", "Nostrils Flare", "Nostrils Spacing", "Nostril Shape Height",
                         "Nostril Shape Width", "Nostril Depth", "Nostril Depth Flare")):
    FACE[77 + _i] = ("Nose", _n)
for _i, _n in enumerate(("Ear Size", "Scale Height", "Scale Width", "Protrusion", "Protrusion Depth", "Rotation",
                         "Position Vertical", "Position Horizontal", "Lower Length", "Lobe", "Upper Length",
                         "Middle Length", "Lower Detail Position", "Lower Detail Protrusion",
                         "Middle Detail Position", "Middle Detail Protrusion", "Upper Detail Position",
                         "Upper Detail Protrusion")):
    FACE[99 + _i] = ("Ears", _n)
for _i, _n in enumerate(("Jaw Size", "Jaw Angle", "Protrusion", "Square", "Corners Height", "Corners Width")):
    FACE[117 + _i] = ("Jaw", _n)
for _i, _n in enumerate(("Size", "Muzzle Depth", "Size Detail Width", "Size Detail Depth", "Corner Angle",
                         "Position", "Position Detail Depth", "Position Detail Height", "Corners Depth",
                         "Corners Width", "Upper Lip Height", "Upper Lip Depth", "Lower Lip Height",
                         "Lower Lip Depth", "Lip Width Lower", "Under Lip Height", "Under Lip Depth",
                         "Above Lip Height", "Above Lip Depth")):
    FACE[123 + _i] = ("Mouth", _n)
for _i, _n in enumerate(("Chin Ball Width", "Chin Ball Height", "Chin Full Width", "Chin Full Height",
                         "Chin Depth Ball", "Chin Depth Full")):
    FACE[142 + _i] = ("Jaw", _n)
for _i, _n in enumerate(("Neck Size Width", "Neck Size Depth", "Adam's Apple Size", "Adam's Apple Position")):
    FACE[148 + _i] = ("Body", _n)
FACE.update({152: ("Jaw", "Chin Double Height"), 153: ("Head", "Scale Ears Width"),
             154: ("Head", "Temple Depth Upper"), 155: ("Face", "Face Region Scale"),
             156: ("Face", "Face Region Depth"), 157: ("Face", "Face Region Thinness"),
             158: ("Face", "Face Region Chubby"), 159: ("Face", "Face Asymmetry One"),
             160: ("Face", "Face Asymmetry Two"), 161: ("Eyebrows", "Inner Drop"), 162: ("Eyebrows", "Outer Drop"),
             163: ("Jaw", "Rotation"), 164: ("Jaw", "Chin Double Width"), 165: ("Nose", "Nose Size Bridge Height"),
             166: ("Mouth", "Lip Width Upper"), 167: ("Eyes", "Eye Region Width"), 168: ("Eyes", "Eye Region Lift"),
             169: ("Eyes", "Eyelid Hang"), 170: ("Eyes", "Eye Gaze Opening"), 171: ("Eyes", "Eye Gaze Eyelid Squint")})


# ---------- reading ----------
class Staffs:
    """The coach tables of one franchise save, read once."""

    def __init__(self, save: FranchiseSave):
        self.save = save
        self.db = save.db
        self.prof = FR._table(self.db, "D_COACH_PROF")
        self.staff = FR._table(self.db, "D_COACH_STAFF")
        if any(r["COACH_NUM"] != i for i, r in enumerate(self.prof.rows)):
            raise SaveError("This franchise's coach list isn't in the order League Builder expects; nothing was read.")
        self._nums_at = self.db.structs["D_COACH_STAFF"].by_name["COACH_NUMS"].offset

    def nums(self, slot: int) -> list[int]:
        """The six coaches of a team slot, by coach number (None for an empty role)."""
        o = self.staff.row_offsets[slot] + self._nums_at
        return [n - 1 if n else None for n in struct.unpack_from("<6H", self.db.raw, o)]

    def set_nums(self, slot: int, nums: list[int | None]) -> None:
        o = self.staff.row_offsets[slot] + self._nums_at
        struct.pack_into("<6H", self.db.raw, o, *[0 if n is None else n + 1 for n in nums])

    def app(self, num: int):
        return self.prof.children[num]["D_PLAYER_APP"]

    def pool(self) -> list[int]:
        return [i for i, r in enumerate(self.prof.rows) if r["TEAM"] == FREE]

    def coach(self, num: int) -> dict:
        r = self.prof.rows[num]
        a = self.app(num).rows[0]
        signed = lambda v: v - 256 if v > 127 else v
        return {
            "num": num, "scan": not r["COACH_FLAGS"] & GENERATED, **{k: r[k] for k in (*TEXT, *NUMBERS)}, "team": None if r["TEAM"] == FREE else r["TEAM"],
            "abilities": {g: [[i, signed(m)] for i, m in zip(r[g + "_ATTR"], r[g + "_MODS"])] for g in GROUPS},
            "looks": {**{k: a[k] for k in LOOKS}, "FACE_HAIR_STYLE": list(a["FACE_HAIR_STYLE"]),
                      "face": {i: a["APPEAR_VALUES"][i] for i in FACE}},
        }

    def org_slots(self) -> list[int]:
        """Major League teams and their farm clubs (special teams such as the All-Stars borrow other coaches)."""
        return [t for t in range(len(self.staff.rows)) if t < 30 or farm.parent_of(t) is not None]

    def mismatches(self) -> list[int]:
        """Slots whose staff and coach records disagree about the team (left by an older realign)."""
        return sorted({t for t in self.org_slots() for n in self.nums(t)
                       if n is not None and self.prof.rows[n]["TEAM"] != t})

    def load(self) -> dict:
        names = FR.teams(self.save)
        staff = {t: self.nums(t) for t in range(30)}
        on = {n for ns in staff.values() for n in ns if n is not None}
        user = FR.phase(self.save)["user"]
        return {"teams": names[:30], "user": user if user is not None and user < 30 else 0, "staff": staff,
                "coaches": {n: self.coach(n) for n in sorted(on | set(self.pool()))}, "pool": self.pool(),
                "roles": ROLES, "groups": {g: list(v) for g, v in GROUP_IDS.items()}, "abilities": ABILITY_NAMES,
                "mods": MODS, "looks": {k: list(v) for k, v in LOOKS.items()},
                "face": {i: list(v) for i, v in FACE.items()},
                "mismatch": [names[t] for t in self.mismatches() if t < 30]}


def load(save: FranchiseSave) -> dict:
    return Staffs(save).load()


# ---------- changing ----------
def _int(v, lo: int, hi: int, what: str) -> int:
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{what}: {v!r} isn't a number") from None
    if not lo <= v <= hi:
        raise ValueError(f"{what} goes from {lo} to {hi} (got {v}).")
    return v


def _staff_plan(s: Staffs, plan: dict) -> dict[int, list[int]]:
    """Validate new staffs {slot: [6 coach numbers]}: each coach from that team's staff or the pool, once."""
    pool = set(s.pool())
    out, used = {}, {}
    for t, nums in (plan or {}).items():
        t = int(t)
        if not 0 <= t < 30:
            raise ValueError("Coaching staffs can only be changed for Major League teams.")
        if len(nums) != 6:
            raise ValueError("A staff has six roles.")
        nums = [_int(n, 0, len(s.prof.rows) - 1, "Coach") for n in nums]
        mine = {n for n in s.nums(t) if n is not None}
        for n in nums:
            if n not in mine and n not in pool:
                raise ValueError(f"{s.prof.rows[n]['FIRST_NAME']} {s.prof.rows[n]['LAST_NAME']} works for another "
                                 "team; only unemployed coaches can be signed.")
            if n in used:
                raise ValueError(f"{s.prof.rows[n]['FIRST_NAME']} {s.prof.rows[n]['LAST_NAME']} can't fill two roles.")
            used[n] = t
        out[t] = nums
    return out


def _edit(s: Staffs, num: int, e: dict, employed: bool) -> None:
    db, prof, row = s.db, s.prof, num
    for k, v in e.items():
        if k in TEXT:
            v = str(v).strip()
            if not v:
                raise ValueError("A coach needs a first and last name.")
            try:
                b = v.encode("latin-1")
            except UnicodeEncodeError:
                raise ValueError(f"{v!r}: names can only use Western European letters.") from None
            if len(b) > TEXT[k]:
                raise ValueError(f"{v!r} is too long ({TEXT[k]} letters at most).")
            db.patch(prof, row, k, v)
        elif k in NUMBERS:
            if k in CONTRACT and not employed:
                continue                              # an unemployed coach has no contract
            db.patch(prof, row, k, _int(v, *NUMBERS[k], k.replace("_", " ").title()))
        elif k == "abilities":
            for g, pairs in v.items():
                if g not in GROUPS or len(pairs) != 4:
                    raise ValueError("Each ability group has four abilities.")
                ids = [_int(i, 0, 255, "Ability") for i, _ in pairs]
                if any(i not in GROUP_IDS[g] for i in ids):
                    raise ValueError(f"That ability isn't one of the {g.lower()} group's.")
                if len(set(ids)) != 4:
                    raise ValueError("A coach can't have the same ability twice in one group.")
                mods = [_int(m, -3, 3, "Ability modifier") for _, m in pairs]
                if 0 in mods:
                    raise ValueError("Ability modifiers go from -3 to +3, never 0.")
                db.patch(prof, row, g + "_ATTR", bytes(ids))
                db.patch(prof, row, g + "_MODS", bytes(m & 0xFF for m in mods))
        elif k == "looks":
            edit_looks(db, s.app(num), 0, v)
            if v and not prof.rows[row]["COACH_FLAGS"] & GENERATED:
                _drop_scan(s, num, str(e.get("LAST_NAME", prof.rows[row]["LAST_NAME"])))
        else:
            raise ValueError(f"Unknown coach detail: {k}")


def _drop_scan(s: Staffs, num: int, last: str) -> None:
    """The game ignores the looks of a coach it has a real face for, so edited looks need that switched off. ID is then
    the number of a recorded surname instead of the person: the one another coach of that name has, else none."""
    ids = [r["ID"] for r in s.prof.rows if r["COACH_FLAGS"] & GENERATED and r["LAST_NAME"].lower() == last.strip().lower()]
    s.db.patch(s.prof, num, "ID", max(set(ids), key=ids.count) if ids else 0)
    s.db.patch(s.prof, num, "COACH_FLAGS", s.prof.rows[num]["COACH_FLAGS"] | GENERATED)


def edit_looks(db, app, row: int, v: dict) -> None:
    """Change appearance values (D_PLAYER_APP row) — shared by coaches and players."""
    for lk, lv in v.items():
        if lk in LOOKS:
            db.patch(app, row, lk, _int(lv, *LOOKS[lk], lk.replace("_", " ").title()))
        elif lk == "FACE_HAIR_STYLE":
            if len(lv) != 4:
                raise ValueError("Facial hair has four styles.")
            db.patch(app, row, lk, bytes(_int(x, *FACIAL_HAIR, "Facial hair") for x in lv))
        elif lk == "face":
            vals = bytearray(app.rows[row]["APPEAR_VALUES"])
            for i, x in lv.items():
                i = int(i)
                if i not in FACE:
                    raise ValueError(f"Face slider {i} isn't one League Builder knows.")
                vals[i] = UNSET if x is None else _int(x, 0, 100, " ".join(FACE[i]))
            db.patch(app, row, "APPEAR_VALUES", bytes(vals))
        else:
            raise ValueError(f"Unknown look: {lk}")


def apply(save: FranchiseSave, plan: dict) -> dict:
    """plan = {"staff": {slot: [6 coach numbers]}, "edits": {coach number: {field: value, "abilities": ...,
    "looks": ...}}}. Validates everything first, then changes the save in memory. Returns a summary."""
    s = Staffs(save)
    staffs = _staff_plan(s, plan.get("staff"))
    edits = {_int(k, 0, len(s.prof.rows) - 1, "Coach"): v for k, v in (plan.get("edits") or {}).items()}
    pool = set(s.pool())
    signed, released = [], []
    contract = {}                                     # coach -> (salary, years) to take on
    for t, nums in staffs.items():
        old = s.nums(t)
        for role, n in enumerate(nums):
            if n in pool:
                gone = old[role] if old[role] is not None and old[role] not in nums else None
                if gone is not None:                  # takes on the contract of the coach they replace
                    contract[n] = (s.prof.rows[gone]["SALARY_VAL"], s.prof.rows[gone]["YRS_REMAINING"])
                else:
                    contract[n] = (_role_salary(s, role), 2)
                signed.append((t, role, n))
        released += [(t, n) for n in old if n is not None and n not in nums]
    employed_after = ({n for t in range(30) for n in s.nums(t) if n is not None} - {n for _, n in released}
                      | {n for _, _, n in signed})
    for n in edits:                                   # check every edit before changing anything
        if n not in employed_after and n not in pool | {x for _, x in released}:
            raise ValueError("Only coaches on a Major League staff or out of work can be edited.")
    probe = FranchiseSave.__new__(FranchiseSave)       # validate edits against a scratch copy of the tables
    probe.__dict__.update(save.__dict__)
    from .le90 import LE90File
    probe.db = LE90File(bytes(save.db.raw))
    ps = Staffs(probe)
    for n, e in edits.items():
        _edit(ps, n, e, n in employed_after)

    # all good: change the save
    for t, nums in staffs.items():
        s.set_nums(t, nums)
    for t, n in released:
        s.db.patch(s.prof, n, "TEAM", FREE)
        s.db.patch(s.prof, n, "SALARY_VAL", 0)
        s.db.patch(s.prof, n, "YRS_REMAINING", 0)
    for t, role, n in signed:
        s.db.patch(s.prof, n, "TEAM", t)
        sal, yrs = contract[n]
        s.db.patch(s.prof, n, "SALARY_VAL", sal)
        s.db.patch(s.prof, n, "YRS_REMAINING", yrs)
    for n, e in edits.items():
        _edit(s, n, e, n in employed_after)
    repaired = repair(s)
    name = lambda n: f"{s.prof.rows[n]['FIRST_NAME']} {s.prof.rows[n]['LAST_NAME']}"
    teams = FR.teams(save)
    return {"signed": [f"{name(n)} ({teams[t]}, {ROLES[r].lower()})" for t, r, n in signed],
            "released": [f"{name(n)} ({teams[t]})" for t, n in released],
            "edited": len(edits), "staffs": len(staffs), "repaired": repaired}


def _role_salary(s: Staffs, role: int) -> int:
    pay = sorted(s.prof.rows[n]["SALARY_VAL"] for t in range(30) for n in [s.nums(t)[role]] if n is not None)
    return pay[len(pay) // 2] if pay else 500_000


def repair(s: Staffs) -> list[str]:
    """Each coach on a Major League or farm-club staff gets that team in their own record (an older realign left some
    disagreeing). Special teams (All-Stars, Futures) borrow coaches and are left alone. Returns teams fixed."""
    where: dict[int, list[int]] = {}
    for t in s.org_slots():
        for n in s.nums(t):
            if n is not None:
                where.setdefault(n, []).append(t)
    fixed = set()
    for n, ts in where.items():
        if len(ts) == 1 and s.prof.rows[n]["TEAM"] != ts[0]:
            s.db.patch(s.prof, n, "TEAM", ts[0])
            fixed.add(ts[0])
    names = FR.teams(s.save)
    return [names[t] for t in sorted(fixed)]
