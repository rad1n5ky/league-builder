"""Coaching staff edits on a small fake franchise built with the game's real coach table layout."""
import hashlib
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fmlib import coaches as C            # noqa: E402
from fmlib.save import FranchiseSave      # noqa: E402

COACH_PROF = [("SALARY_VAL", 4, 1), ("YRS_REMAINING", 1, 1), ("ID", 2, 1), ("COACH_NUM", 2, 1),
              ("FIRST_NAME", 1, 16), ("LAST_NAME", 1, 16), ("AGE", 1, 1), ("EXPERIENCE", 1, 1), ("TEAM", 2, 1),
              ("DATA", 1, 1), ("HEIGHT", 1, 1), ("WEIGHT", 2, 1), ("JERSEY_NUM", 1, 1), ("COACH_FLAGS", 1, 1),
              ("CAREER_WINS", 2, 1), ("CAREER_LOSSES", 2, 1), ("PLAYOFF_APP", 1, 1), ("DIV_SERIES_VIC", 1, 1),
              ("CHAMP_SERIES_VIC", 1, 1), ("WRLD_SERIES_VIC", 1, 1), ("BATTING_ATTR", 1, 4), ("BATTING_MODS", 1, 4),
              ("PITCHING_ATTR", 1, 4), ("PITCHING_MODS", 1, 4), ("MISC_ATTR", 1, 4), ("MISC_MODS", 1, 4),
              ("MANAGER_ATTR", 1, 4), ("MANAGER_MODS", 1, 4)]
ACC = [("PACKED_U32", 4, 3), ("BAT", 2, 1), ("ACCESSORY_COLORS", 1, 60)] + [(n, 1, 1) for n in (
    "BAT_GRIP", "BATTING_GLOVES", "CATCHER_MASK", "CATCHER_SHN_GRD", "CHEST_PROTECTOR", "COMP_SLEEVES",
    "ELBOW_GUARD", "GLASSES", "GLOVE", "SHOES", "SHIN_GUARD", "WRIST_BRACES")]
APP = [("PACKED_U32", 4, 3), ("FACE_HAIR_STYLE", 1, 4)] + [(n, 1, 1) for n in (
    "SKIN_U", "SKIN_V", "WEIGHT_ADJUST", "HEAD_SCALE", "NECK_SCALE", "SHOULDERS_SCALE", "SLEEVES_SCALE", "SPINE_SCALE",
    "COLLARBONE_SCALE", "HIPS_SCALE", "THIGHS_SCALE", "GLUTES_SCALE", "ARMS_SCALE", "BROW_COLOR_U", "BROW_COLOR_V",
    "FACIAL_H_COLOR_U", "FACIAL_H_COLOR_V", "HAIR_COLOR_U", "HAIR_COLOR_V", "COLOR_CONTRAST", "HAIR_ROUGHNESS",
    "HEAD_SHAPE", "HAIR_STYLE", "PIMPLES", "MOLES", "HC_STRAND_U", "HC_STRAND_V", "HC_STRAND_TYPE",
    "HC_STRAND_SLIDER", "HC_STRAND_ALPHA")] + [("APPEAR_VALUES", 1, 194), ("CURR_SKIN_EFF", 1, 1)]
STRUCTS = {"D_TEAM_PROF": [("CITY_NAME", 1, 20), ("TEAM_NAME", 1, 20)], "D_GAME_OPTIONS": [("MODESTATE", 1, 1),
           ("CURRENTTEAM", 2, 1)], "D_TEAM_STATS": [("GAMES", 2, 1)], "D_COACH_PROF": COACH_PROF,
           "D_PLAYER_ACC": ACC, "D_PLAYER_APP": APP, "D_COACH_STAFF": [("DB_TYPE", 1, 1), ("COACH_NUMS", 12, 1)]}
SLOTS, POOL = 154, 10
ABIL = {"BATTING": [5, 6, 7, 8], "PITCHING": [24, 25, 28, 31], "MISC": [11, 12, 13, 15], "MANAGER": [5, 24, 11, 59]}


def _row(fields, vals):
    out = b""
    for n, elem, cnt in fields:
        v = vals.get(n, 0)
        if isinstance(v, str):
            out += v.encode("latin-1").ljust(elem * cnt, b"\0")
        elif isinstance(v, (bytes, list)):
            out += bytes(v).ljust(elem * cnt, b"\0")
        else:
            out += v.to_bytes(elem * cnt, "little")
    return out


def _db(structs, data):
    desc = b""
    for name, fields in structs.items():
        desc += name.encode().ljust(16, b"\0") + struct.pack("<II", 32 * len(fields), len(fields))
        for i, (n, elem, cnt) in enumerate(fields):
            desc += n.encode().ljust(22, b"\0") + struct.pack("<5H", i, elem, cnt, elem * cnt, 0)
    return b"LE90" + struct.pack("<I", len(desc)) + b"[DESC]" + desc + b"[DATA]" + data


def _block(name, rows):
    return name.encode().ljust(16, b"\0") + struct.pack("<I", len(rows)) + b"".join(rows)


def fake_franchise(folder):
    teams = [_row(STRUCTS["D_TEAM_PROF"], {"CITY_NAME": f"City{i}", "TEAM_NAME": f"Team{i}"}) for i in range(SLOTS)]
    coaches = []
    n = 30 * 6 + POOL
    for c in range(n):
        team = c // 6 if c < 180 else C.FREE
        vals = {"COACH_NUM": c, "FIRST_NAME": "Coach", "LAST_NAME": f"No{c}", "TEAM": team, "AGE": 50, "HEIGHT": 72,
                "WEIGHT": 200, "SALARY_VAL": 0 if team == C.FREE else 500_000 + c, "YRS_REMAINING": 0 if team == C.FREE else 2}
        for g, ids in ABIL.items():
            vals[g + "_ATTR"], vals[g + "_MODS"] = ids, [1, 2, 0xFF, 0xFD]
        app = _row(APP, {"HAIR_STYLE": 3, "APPEAR_VALUES": [C.UNSET] * 194})
        coaches.append(_row(COACH_PROF, vals) + _block("D_PLAYER_ACC", [_row(ACC, {})])
                       + _block("D_PLAYER_APP", [app]))
    staff = [_row(STRUCTS["D_COACH_STAFF"], {"DB_TYPE": 1, "COACH_NUMS": struct.pack(
        "<6H", *[(t * 6 + r + 1) if t < 30 else 0 for r in range(6)])}) for t in range(SLOTS)]
    data = (_block("D_TEAM_PROF", teams) + _block("D_GAME_OPTIONS", [_row(STRUCTS["D_GAME_OPTIONS"],
            {"MODESTATE": 2, "CURRENTTEAM": 13})]) + _block("D_TEAM_STATS", [b"\0\0"] * SLOTS)
            + _block("D_COACH_PROF", coaches) + _block("D_COACH_STAFF", staff))
    first = _db({"D_DUMMY": [("X", 1, 1)]}, _block("D_DUMMY", [b"\0"]))
    raw = first + b"\0" * 16 + _db(STRUCTS, data)
    os.makedirs(folder, exist_ok=True)
    packed = zlib.compress(raw)
    info = b"Coach test".ljust(128, b"\0") + struct.pack("<II", 1, 0) + hashlib.sha256(packed).digest()
    for name, d in (("SAVE_000", packed), ("SAVEINFO", info)):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(d)


class Coaches(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, "FRANTEST")
        fake_franchise(self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        return FranchiseSave(self.folder)

    def test_load(self):
        d = C.load(self.save())
        self.assertEqual(d["staff"][13], [78, 79, 80, 81, 82, 83])
        self.assertEqual(d["pool"], list(range(180, 190)))
        self.assertEqual(d["user"], 13)
        c = d["coaches"][78]
        self.assertEqual(c["abilities"]["BATTING"], [[5, 1], [6, 2], [7, -1], [8, -3]])
        self.assertEqual(c["looks"]["face"][34], C.UNSET)
        self.assertEqual(d["mismatch"], [])

    def test_swap_sign_edit_round_trip(self):
        s = self.save()
        new = [78, 80, 79, 81, 185, 83]                   # hitting <-> pitching, sign 185 at third base
        r = C.apply(s, {"staff": {13: new}, "edits": {78: {
            "FIRST_NAME": "Ryan", "LAST_NAME": "Radinsky", "JERSEY_NUM": 19,
            "abilities": {"BATTING": [[7, 3], [59, 2], [60, -1], [5, 1]]},
            "looks": {"HAIR_STYLE": 98, "FACE_HAIR_STYLE": [29, 73, 73, 73], "face": {"34": 60, "35": None}}}}})
        self.assertEqual(r["released"], ["Coach No82 (City13 Team13)"])
        self.assertEqual(len(r["signed"]), 1)
        s.write()
        d = C.load(self.save())
        self.assertEqual(d["staff"][13], new)
        m = d["coaches"][78]
        self.assertEqual((m["FIRST_NAME"], m["LAST_NAME"], m["JERSEY_NUM"]), ("Ryan", "Radinsky", 19))
        self.assertEqual(m["abilities"]["BATTING"], [[7, 3], [59, 2], [60, -1], [5, 1]])
        self.assertEqual(m["looks"]["HAIR_STYLE"], 98)
        self.assertEqual(m["looks"]["FACE_HAIR_STYLE"], [29, 73, 73, 73])
        self.assertEqual((m["looks"]["face"][34], m["looks"]["face"][35]), (60, C.UNSET))
        signed, gone = d["coaches"][185], d["coaches"][82]
        self.assertEqual((signed["team"], signed["SALARY_VAL"], signed["YRS_REMAINING"]), (13, 500_082, 2))
        self.assertEqual((gone["team"], gone["SALARY_VAL"], gone["YRS_REMAINING"]), (None, 0, 0))
        self.assertIn(82, d["pool"])
        self.assertNotIn(185, d["pool"])

    def test_bad_plans_change_nothing(self):
        bad = [{"staff": {13: [78] * 6}},                                  # one coach in two roles
               {"staff": {13: [78, 79, 80, 81, 82, 0]}},                   # another team's coach
               {"staff": {40: [185] * 6}},                                 # not a Major League team
               {"edits": {78: {"abilities": {"BATTING": [[61, 1], [5, 1], [6, 1], [7, 1]]}}}},   # pitching id
               {"edits": {78: {"abilities": {"MISC": [[11, 1], [11, 1], [12, 1], [13, 1]]}}}},   # repeated
               {"edits": {78: {"abilities": {"MISC": [[63, 0], [11, 1], [12, 1], [13, 1]]}}}},   # modifier 0
               {"edits": {78: {"LAST_NAME": "X" * 16}}},
               {"edits": {78: {"JERSEY_NUM": 100}}},
               {"staff": {13: [78, 80, 79, 81, 185, 83]}, "edits": {78: {"AGE": 5}}}]          # one bad edit
        for plan in bad:
            s = self.save()
            before = bytes(s.db.raw)
            with self.assertRaises(ValueError, msg=plan):
                C.apply(s, plan)
            self.assertEqual(bytes(s.db.raw), before, plan)

    def test_editing_looks_drops_the_scanned_face(self):
        s = self.save()
        st = C.Staffs(s)
        for n, flags, last, pid in ((78, 4, "Prior", 999), (79, 5, "Prior", 4321), (80, 4, "Other", 77), (81, 4, "Third", 88)):
            for f, v in (("COACH_FLAGS", flags), ("LAST_NAME", last), ("ID", pid)):
                s.db.patch(st.prof, n, f, v)
        s.write()
        self.assertEqual([C.load(self.save())["coaches"][n]["scan"] for n in (78, 79)], [True, False])
        s = self.save()
        C.apply(s, {"edits": {78: {"looks": {"face": {34: 60}}}, 79: {"looks": {"HAIR_STYLE": 5}},
                              80: {"looks": {"HAIR_STYLE": 5}}, 81: {"LAST_NAME": "Fourth"}}})
        s.write()
        rows = C.Staffs(self.save()).prof.rows
        self.assertEqual([(rows[n]["COACH_FLAGS"], rows[n]["ID"]) for n in (78, 79, 80, 81)], [(5, 4321), (5, 4321), (5, 0), (4, 88)])

    def test_rainbow_hair_colours_are_refused(self):
        for k in ("HAIR_COLOR_V", "BROW_COLOR_V", "FACIAL_H_COLOR_V"):
            C.apply(self.save(), {"edits": {78: {"looks": {k: 16}}}})
            with self.assertRaises(ValueError):
                C.apply(self.save(), {"edits": {78: {"looks": {k: 5}}}})

    def test_repair_mismatch(self):
        s = self.save()
        st = C.Staffs(s)
        a, b = st.nums(14), st.nums(25)                     # an old realign: staff rows moved, coaches' TEAM didn't
        st.set_nums(14, b)
        st.set_nums(25, a)
        self.assertEqual(st.mismatches(), [14, 25])
        r = C.apply(s, {"edits": {78: {"JERSEY_NUM": 7}}})
        self.assertEqual(r["repaired"], ["City14 Team14", "City25 Team25"])
        self.assertEqual(C.Staffs(s).mismatches(), [])


class RealignCoaches(unittest.TestCase):
    def test_coaches_follow_their_staff(self):
        from fmlib import farm
        from fmlib.le90 import LE90File
        with tempfile.TemporaryDirectory() as tmp:
            fake_franchise(tmp)
            db = LE90File(zlib.decompress(open(os.path.join(tmp, "SAVE_000"), "rb").read()))
        moved = farm.move_coaches(db, {13: 25, 25: 13})
        self.assertEqual(moved, 12)
        teams = [r["TEAM"] for r in db.table("D_COACH_PROF").rows]
        self.assertEqual(teams[78:84], [25] * 6)
        self.assertEqual(teams[150:156], [13] * 6)
        self.assertEqual(teams[180], C.FREE)


if __name__ == "__main__":
    unittest.main()
