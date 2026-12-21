"""Created-player slots. The round trip needs a real saved roster and exports (set LB_PROFILE_SAVE to a profile's
save folder holding a ROST... and CPLY... slots); without one only the bit helpers are checked."""
import os
import shutil
import tempfile
import unittest

from fmlib import created as CR
from fmlib.save import SaveSlot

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
