"""Created-player slots. The round trip needs a real saved roster and exports (set LB_PROFILE_SAVE to a profile's
save folder holding a ROST... and CPLY... slots); without one the bit helpers are checked, and new players on a
small fake roster with the same table nesting."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest
import unittest.mock
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fmlib import created as CR
from fmlib.save import SaveSlot
from test_coaches import ACC, APP, _block, _db, _row

SAVE = os.environ.get("LB_PROFILE_SAVE", "")


class Bits(unittest.TestCase):
    def test_put_and_get(self):
        v = 0
        for start, width in CR.PACKED.values():
            v = CR._put(v, start, width, (1 << width) - 2)
        for start, width in CR.PACKED.values():
            self.assertEqual(CR._bits(v, start, width), (1 << width) - 2)
        self.assertEqual(CR._bits(CR._put(v, 9, 7, 73), 9, 7), 73)


@unittest.skipUnless(SAVE and os.path.isdir(SAVE), "no real profile save to test with")
class RealRoster(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, "save")
        shutil.copytree(SAVE, self.root)
        self.roster = CR.rosters(self.root)[0]["folder"]
        self.exports = CR.exports(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_reimport_is_exact(self):
        s = CR.open_roster(self.roster)
        p = CR.Players(s.db)
        for e in self.exports:
            src = CR.Players(SaveSlot(e["folder"]).db)
            i = src.prof.rows[0]["DATABASE_INDEX"]
            same = p.used(i) and all(bytes(s.db.raw[a:b]) == bytes(src.db.raw[c:d]) for (_, a, b), (_, c, d)
                                     in zip(p.spans(i)[1:], src.spans(0, s.db._kids)[1:]))
            if same and p.prog is not None:       # import gives the slot the created players' usual progression row
                o0 = p.prog.row_offsets[i]
                others = [bytes(s.db.raw[p.prog.row_offsets[j]:p.prog.row_offsets[j] + 295]) for j in CR.SLOTS
                          if j != i and p.used(j)]
                same = not others or bytes(s.db.raw[o0:o0 + 295]) == others[0]
            if same:
                before = bytes(s.db.raw)
                CR.apply(s, {"imports": {i: e["folder"]}})
                self.assertEqual(before, bytes(s.db.raw))
                return
        self.skipTest("no export matches its slot")

    def test_import_edit_clear_write(self):
        s = CR.open_roster(self.roster)
        p = CR.Players(s.db)
        empty = [i for i in CR.SLOTS if not p.used(i)]
        used = [i for i in CR.SLOTS if p.used(i)]
        e = self.exports[0]
        src = CR.Players(SaveSlot(e["folder"]).db).summary(0)
        plan = {"imports": {empty[0]: e["folder"]}, "clear": [used[-1]],
                "edits": {empty[0]: {"jersey": 42, "ratings": {"SPEED": 90}, "looks": {"HAIR_STYLE": 12}},
                          used[0]: {"first": "Test", "last": "Player", "height": 75, "bats": 1, "throws": 1}}}
        for bad in ({"imports": {empty[0]: e["folder"]}, "clear": [empty[0]]}, {"edits": {empty[1]: {"first": "x"}}},
                    {"edits": {used[0]: {"ratings": {"SPEED": 200}}}}, {"edits": {used[0]: {"jersey": 100}}}):
            before = bytes(s.db.raw)
            with self.assertRaises(Exception):
                CR.apply(s, bad)
            self.assertEqual(before, bytes(s.db.raw))
        CR.apply(s, plan)
        s.write()
        q = CR.Players(CR.open_roster(self.roster).db)
        got = q.summary(empty[0])
        self.assertEqual((got["first"], got["last"], got["throws"], got["bats"], got["height"]),
                         (src["first"], src["last"], src["throws"], src["bats"], src["height"]))
        self.assertEqual((got["jersey"], got["ratings"]["SPEED"], got["looks"]["HAIR_STYLE"], got["team"]), (42, 90, 12, 255))
        self.assertEqual(q.prof.rows[empty[0]]["DATABASE_INDEX"], empty[0])
        u = q.summary(used[0])
        self.assertEqual((u["first"], u["last"], u["height"], u["bats"], u["throws"]), ("Test", "Player", 75, 1, 1))
        self.assertFalse(q.used(used[-1]))
        self.assertEqual(q.prof.rows[used[-1]]["DATABASE_INDEX"], used[-1])

    def test_export_slot_and_edit_export(self):
        s = CR.open_roster(self.roster)
        p = CR.Players(s.db)
        slot = next(i for i in CR.SLOTS if p.used(i))
        CR.apply(s, {"edits": {slot: {"ratings": {"STAMINA": 66}}}})
        out = CR.export_slot(s, slot, self.exports[0]["folder"])
        e = CR.open_export(out)
        got = CR.load_export(e)["player"]
        self.assertEqual((got["first"], got["ratings"]["STAMINA"]), (p.summary(slot)["first"], 66))
        self.assertEqual(e.label, f"{got['first']} {got['last']}")
        CR.apply_export(e, {"jersey": 9, "looks": {"HAIR_STYLE": 3}})
        with self.assertRaises(ValueError):
            CR.apply_export(e, {"jersey": 300})
        e.write()
        got = CR.load_export(CR.open_export(out))["player"]
        self.assertEqual((got["jersey"], got["looks"]["HAIR_STYLE"], got["ratings"]["STAMINA"]), (9, 3, 66))
        self.assertIn(out, [x["folder"] for x in CR.exports(self.root)])


if __name__ == "__main__":
    unittest.main()


# ---------- a fake roster: every player table League Builder touches, with child blocks where the game has them ----------
PITCH = [f % n for n in range(6) for f in ("PITCH_TYPE_%d", "VELOCITY_%d", "CCONTROL_%d", "PITCH_MOVEMENT_%d",
                                             "PITCH_USAGE_%d")]
ATTS = [(n, 1, 1) for n in (
    "A", "B", "C", "RANK", "CONTACT_LEFT", "CONTACT_RIGHT", "POWER_LEFT", "POWER_RIGHT", "PLATE_VISION",
    "PLATE_DISCIPLINE", "BATTING_CLUTCH", "BUNTING_ABILITY", "DRG_BUNTING_ABLT", "POTENTIAL", "SPEED",
    "BASE_STEALING", "BASERUNNING_AGG", "ARM_STRENGTH", "ARM_ACCURACY", "FIELDING_ABILITY", "REACTION_TIME",
    "REACTION_RIGHT", "REACTION_FORWARD", "REACTION_BACK", "BLOCKING", "DURABILITY", "POP_TIME", "D", "E", "STAMINA", "PITCHING_CLUTCH", "HITS_PER_BF", "HITS_PER_BF_RGHT",
    "HR_PER_BF", "K_PER_BF_LEFT", "K_PER_BF_RIGHT", "BB_PER_BF", *PITCH)]
PROF = [("FIRST_NAME", 1, 16), ("LAST_NAME", 1, 16), ("FIRST_NAME_ID", 2, 1), ("LAST_NAME_ID", 2, 1),
        ("POSITION", 1, 1), ("DATABASE_INDEX", 2, 1), ("UNSIGNED_PACK", 4, 7), ("SIGNED_PACK", 4, 1)]
FAKE = {"D_PLR_PROFILE": PROF, "D_CONTRACT": [("YEARS", 1, 1)], "D_STANCE_DATA": [("BYTES", 1, 9)],
        "D_PLAYER_ACC": ACC, "D_PLAYER_APP": APP, "D_PLAYER_ATTS": ATTS, "D_PLAYER_STATS": [("GAMES", 2, 1)],
        "D_PITCHER_STATS": [("WINS", 2, 1)], "D_CAREER_TOTALS": [("HITS", 4, 1)],
        "D_CAREER_STATS": [("YEAR", 2, 1), ("HITS", 2, 1)], "D_CAREER_AWARDS": [("MVP", 1, 1)],
        "D_PROG_ATTRS": [("INIT_VALUES", 1, 59), ("CURR_VALUES", 4, 59)]}
N = CR.FIRST_SLOT + CR.SLOT_COUNT


def _player(i, made):
    """One player's rows per table. `made`: None (empty created slot), or a dict of what sets them apart."""
    m = made or {}
    prof = {"DATABASE_INDEX": i, "SIGNED_PACK": m.get("team", 255) | 0x7F00,
            "UNSIGNED_PACK": struct.pack("<7I", 0, 0, 0, 393216, 0, 0, 0)}
    if made is None:
        prof.update(FIRST_NAME_ID=65535, LAST_NAME_ID=65535)
    else:
        prof.update(FIRST_NAME=m["first"], LAST_NAME=m["last"], FIRST_NAME_ID=65533, LAST_NAME_ID=65533, POSITION=3,
                    UNSIGNED_PACK=struct.pack("<7I", (74 << 9) | (1 << 23), 0, 0, 393216, 17 | (17 << 7), 0, 0))
    atts = {} if made is None else {"A": 7, "RANK": 1, "POTENTIAL": 99, "SPEED": 88, "POP_TIME": 3, "E": 9,
                                    "PITCH_TYPE_0": 6, "VELOCITY_0": 80, "PITCH_USAGE_0": 100,
                                    **{"PITCH_TYPE_%d" % n: 255 for n in range(1, 6)}}
    app = {"APPEAR_VALUES": [255] * 194} if made is None else {
        "HAIR_STYLE": m["hair"], "HEAD_SHAPE": 71, "SKIN_U": 40, "APPEAR_VALUES": [m["hair"]] * 194}
    return {
        "D_PLR_PROFILE": _row(PROF, prof) + _block("D_CONTRACT", [bytes([m.get("years", 0)])])
        + _block("D_STANCE_DATA", [bytes([m.get("stance", 0)] * 9)]),
        "D_PLAYER_ACC": _row(ACC, {"GLOVE": m.get("glove", 0)}), "D_PLAYER_APP": _row(APP, app),
        "D_PLAYER_ATTS": _row(ATTS, atts), "D_PLAYER_STATS": b"\0\0", "D_PITCHER_STATS": b"\0\0",
        "D_CAREER_TOTALS": b"\0" * 4,
        "D_CAREER_STATS": [struct.pack("<HH", m.get("year", 0), 0) + _block("D_CAREER_AWARDS", [b"\0"])
                           for _ in range(CR.CAREER_ROWS)],
        "D_PROG_ATTRS": bytes(295) if not m.get("prog") else bytes([1] + [0] * 58) + struct.pack("<59f", *[1.0] * 59)}


def _save(folder, players, label):
    data = b""
    for name in ("D_PLR_PROFILE", *CR.ROW_TABLES, "D_CAREER_STATS", "D_PROG_ATTRS"):
        rows = [r for p in players for r in (p[name] if isinstance(p[name], list) else [p[name]])]
        if name == "D_PROG_ATTRS" and len(players) == 1:
            continue                                      # an export has no progression row
        data += _block(name, rows)
    packed = zlib.compress(_db(FAKE, data))
    os.makedirs(folder)
    info = label.encode().ljust(128, b"\0") + struct.pack("<II", 1, 0) + hashlib.sha256(packed).digest()
    for n, d in (("SAVE_000", packed), ("SAVEINFO", info)):
        with open(os.path.join(folder, n), "wb") as f:
            f.write(d)


UNO = {"first": "uno", "last": "Random", "hair": 12, "years": 3, "stance": 5, "glove": 4, "prog": True}
DOS = {"first": "dos", "last": "Export", "hair": 30, "years": 2, "stance": 8, "glove": 6}
ANA = {"first": "ana", "last": "Export", "hair": 50, "years": 1, "stance": 9, "glove": 7}


class NewPlayer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.roster = os.path.join(self.tmp.name, "ROST0000000000000001")
        self.export = os.path.join(self.tmp.name, "CPLY0000000000000001")
        self.first = CR.FIRST_SLOT
        _save(self.roster, [_player(i, {"first": "Real", "last": f"No{i}", "hair": 1, "team": i % 30}
                                    if i < self.first else UNO if i == self.first else None) for i in range(N)], "ROSTER")
        _save(self.export, [_player(0, DOS)], "dos")
        # stand-ins for the built-in male and female players, shaped like this fake roster
        builtin = os.path.join(self.tmp.name, "builtin")
        _save(os.path.join(builtin, "CPLY_male"), [_player(0, DOS)], "CF")
        _save(os.path.join(builtin, "CPLY_female"), [_player(0, ANA)], "PITCHER")
        patch = unittest.mock.patch.object(CR, "BUILTIN", builtin)
        patch.start()
        self.addCleanup(patch.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def others(self, raw, p, slots):
        """The save's bytes with these slots' own rows blanked out."""
        raw = bytearray(raw)
        for i in slots:
            for _, a, b in p.spans(i):
                raw[a:b] = bytes(b - a)
            o = p.prog.row_offsets[i]
            raw[o:o + 295] = bytes(295)
        return bytes(raw)

    def test_delete_export(self):
        root = os.path.dirname(self.export)
        keep = tempfile.mkdtemp()
        with self.assertRaises(CR.SaveError):
            CR.delete_export(root, self.roster, keep)                  # a roster is never deleted
        self.assertTrue(os.path.isdir(self.roster))
        got = CR.delete_export(root, self.export, keep)
        self.assertFalse(os.path.exists(self.export))
        self.assertTrue(os.path.isfile(os.path.join(got["backup"], "SAVE_000")))

    def test_empty_then_new_in_one_apply(self):
        s = CR.open_roster(self.roster)
        got = CR.apply(s, {"clear": [self.first], "new": [self.first],
                           "edits": {self.first: {"first": "Eric", "last": "Davis"}}})
        self.assertEqual((got["created"], got["cleared"]), (["Eric Davis"], 0))
        x = CR.Players(s.db).summary(self.first)
        self.assertEqual((x["first"], x["ratings"]["SPEED"]), ("Eric", CR.NEW_RATING))

    def test_new_male(self):
        s = CR.open_roster(self.roster)
        d = CR.load(s)["new_player"]
        self.assertEqual([d[b]["looks"]["HAIR_STYLE"] for b in ("male", "female")], [30, 50])
        self.assertEqual((d["male"]["first"], d["male"]["ratings"]["SPEED"]), ("New", CR.NEW_RATING))
        before, slot = bytes(s.db.raw), self.first + 1
        got = CR.apply(s, {"new": [slot], "edits": {slot: {"first": "Eric", "last": "Davis", "pos": 7, "jersey": 44,
                           "ratings": {"SPEED": 95}, "looks": {"HAIR_STYLE": 74, "face": {"34": 60}}}}})
        self.assertEqual((got["created"], got["edited"], got["imported"]), (["Eric Davis"], [], []))
        s.write()
        s = CR.open_roster(self.roster)
        p = CR.Players(s.db)
        x = p.summary(slot)
        self.assertEqual((x["first"], x["last"], x["pos_name"], x["jersey"], x["team"]), ("Eric", "Davis", "CF", 44, 255))
        self.assertEqual((x["ratings"]["SPEED"], x["ratings"]["POWER_LEFT"], x["looks"]["HAIR_STYLE"],
                          x["looks"]["face"][34]), (95, 50, 74, 60))
        r = p.prof.rows[slot]
        self.assertEqual((r["DATABASE_INDEX"], r["FIRST_NAME_ID"], r["SIGNED_PACK"] >> 8), (slot, CR.CUSTOM_NAME, 0xE07F))   # and "not a pitcher"
        # everything else came from the built-in player
        t = s.db.table("D_PLR_PROFILE")
        self.assertEqual((t.children[slot]["D_CONTRACT"].rows[0]["YEARS"], t.children[slot]["D_STANCE_DATA"].rows[0]["BYTES"][0],
                          p.rows["D_PLAYER_ACC"].rows[slot]["GLOVE"], p.rows["D_PLAYER_ATTS"].rows[slot]["E"]), (2, 8, 6, 9))
        # their progression row follows their ratings (the roster has a created player to take the row's shape from)
        o = p.prog.row_offsets[slot]
        k = CR._prog_index(s.db, "SPEED")
        self.assertEqual((s.db.raw[o + k], struct.unpack_from("<f", s.db.raw, o + 59 + 4 * k)[0]), (95, 95.0))
        # and nobody else changed
        self.assertEqual(self.others(before, p, [slot]), self.others(s.db.raw, p, [slot]))
        self.assertEqual(len(before), len(s.db.raw))

    def test_new_female_and_male_together(self):
        s = CR.open_roster(self.roster)
        a, b = self.first + 3, self.first + 4
        CR.apply(s, {"new": [a, b], "clear": [self.first], "bodies": {str(a): "female"},
                     "edits": {a: {"first": "Ana", "last": "Larkin", "pos": 0}}})
        p = CR.Players(s.db)
        self.assertFalse(p.used(self.first))
        self.assertEqual([p.summary(i)["looks"]["HAIR_STYLE"] for i in (a, b)], [50, 30])
        self.assertEqual([p.summary(i)["pos_name"] for i in (a, b)], ["P", "CF"])

    def test_refusals_change_nothing(self):
        s = CR.open_roster(self.roster)
        before, e = bytes(s.db.raw), self.first + 1
        for bad in ({"new": [self.first]}, {"new": [e], "imports": {e: self.export}},
                    {"new": [e], "edits": {e: {"ratings": {"SPEED": 300}}}}, {"new": [e], "edits": {e: {"first": ""}}},
                    {"new": [e], "bodies": {e: "other"}}, {"new": [CR.FIRST_SLOT - 1]}):
            with self.assertRaises(Exception):
                CR.apply(s, bad)
            self.assertEqual(before, bytes(s.db.raw))

    def test_pitcher_role(self):
        folder = CR.new_export(self._profile(), "male", {"first": "Rob", "last": "Dibble", "pos": 0, "role": 2})["folder"]
        see = lambda t: (CR.Players(t.db).get(0, "role"), CR.load_export(t)["player"]["role"])
        t = CR.open_export(folder)
        self.assertEqual(see(t), (2, 2))
        team = CR.Players(t.db).get(0, "team")
        for edits, want in (({"pos": 7}, (7, None)), ({"pos": 0}, (0, 0)), ({"role": 1}, (1, 1)), ({"pos": 0}, (1, 1)),
                            ({"role": 1, "pos": 3}, (7, None))):       # a role left over from before a position change
            CR._edit(CR.Players(t.db), 0, edits)
            self.assertEqual(see(t), want, edits)
        self.assertEqual(CR.Players(t.db).get(0, "team"), team)
        with self.assertRaises(ValueError):
            CR._edit(CR.Players(t.db), 0, {"role": 3})

    def _profile(self):
        root = os.path.join(tempfile.mkdtemp(), "0123456789abcdef0011223344556677")
        os.makedirs(root)
        return root

    def test_new_export_needs_no_roster(self):
        top = tempfile.mkdtemp()
        with self.assertRaises(CR.SaveError):                                       # the game has made no save folder yet
            CR.new_export(top, "male", {"first": "Ana", "last": "Larkin"})
        root = os.path.join(top, "profile", "save", "0123456789abcdef0011223344556677")          # the only place the game looks
        os.makedirs(root)
        got = CR.new_export(os.path.dirname(root), "female", {"first": "Ana", "last": "Larkin", "pos": 5})
        x = CR.load_export(CR.open_export(got["folder"]))["player"]
        self.assertEqual((got["name"], x["pos_name"], x["looks"]["HAIR_STYLE"], x["ratings"]["SPEED"]),
                         ("Ana Larkin", CR.POSITIONS[5], 50, CR.NEW_RATING))
        with self.assertRaises(ValueError):
            CR.new_export(root, "male", {"first": "", "last": "x"})
        self.assertEqual(os.listdir(root), [os.path.basename(got["folder"])])       # nothing written for a bad one
        self.assertEqual(CR.player_folder(root), root)
        self.assertEqual(CR.player_folder(top), root)
        os.makedirs(os.path.join(os.path.dirname(root), "f" * 32))                  # another account's, newer
        with open(os.path.join(top, "profile", "account.uid"), "wb") as f:
            f.write(bytes.fromhex("0123456789abcdef0011223344556677")[::-1])
        self.assertEqual(CR.player_folder(top), root)

    def test_export_the_new_player(self):
        s = CR.open_roster(self.roster)
        slot = self.first + 1
        CR.apply(s, {"new": [slot], "edits": {slot: {"first": "Rob", "last": "Dibble", "pos": 0}}})
        out = CR.export_slot(s, slot, self.tmp.name)                   # no export from the game needed
        self.assertEqual(os.path.dirname(out), self.tmp.name)
        x = CR.load_export(CR.open_export(out))["player"]
        self.assertEqual((x["first"], x["last"], x["pos_name"], x["ratings"]["STAMINA"]), ("Rob", "Dibble", "P", 50))


@unittest.skipUnless(os.environ.get("LB_PROFILE_SAVE"), "set LB_PROFILE_SAVE to a real save folder")
class BuiltinPlayers(unittest.TestCase):
    def test_both_fit_a_real_roster(self):
        roster = CR.rosters(os.environ["LB_PROFILE_SAVE"])[0]["folder"]
        s = CR.open_roster(roster)
        p = CR.Players(s.db)
        a, b = [i for i in CR.SLOTS if not p.used(i)][:2]
        CR.apply(s, {"new": [a, b], "bodies": {b: "female"}})
        p = CR.Players(s.db)
        self.assertEqual([p.summary(i)["height"] for i in (a, b)], [74, 67])
        self.assertEqual([p.summary(i)["ratings"]["SPEED"] for i in (a, b)], [50, 50])
        with tempfile.TemporaryDirectory() as out:
            self.assertEqual(CR.load_export(CR.open_export(CR.export_slot(s, b, out)))["player"]["height"], 67)
