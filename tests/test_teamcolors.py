"""The colour table (GAMECOLORS): teams keep their colours when they move, whatever order things happen in."""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fmlib import farm, gamefiles, league, teamcolors as T   # noqa: E402

col = lambda n: ["#%06x" % (n * 1001 + 1), "#%06x" % (0xF00000 + n)]


def table():
    d = bytearray(T.SIZE)
    d[0x40:0x48] = b"VOIDASS0"
    for s in range(154):
        if s != 119:                                    # a club without colours of its own
            T._put(d, "main", s, col(s))
    for s in range(30):
        if s != 2:
            T._put(d, "cc", s, col(500 + s))
    return bytes(d)


class TeamColors(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        env = unittest.mock.patch.dict(os.environ, {"APPDATA": os.path.join(t.name, "appdata")})
        env.start()
        self.addCleanup(env.stop)
        self.romfs = os.path.join(t.name, "romfs")
        self.path = os.path.join(self.romfs, *T.REL)
        os.makedirs(os.path.dirname(self.path))
        self.write(table())

    def write(self, d):
        with open(self.path, "wb") as f:
            f.write(d)

    def read(self):
        with open(self.path, "rb") as f:
            return f.read()

    def rec(self, **step):
        league.record(self.romfs, step, "x")

    def at(self, slot, kind="main"):
        return T.colors(self.romfs)[kind].get(slot)

    def test_realign_takes_farm_and_city_connect_along(self):
        self.rec(op="realign", a=13, b=2)
        self.assertEqual((self.at(2), self.at(13)), (col(13), col(2)))
        for lv in farm.LEVELS:
            self.assertEqual(self.at(farm.AFFILIATES[lv][2]), col(farm.AFFILIATES[lv][13]))
        self.assertEqual(self.at(2, "cc"), col(513))
        self.assertEqual(self.at(13, "cc"), col(513))       # the other team has none: its slot keeps something to show
        self.assertEqual(self.at(5), col(5))

    def test_there_and_back(self):
        for step in ({"op": "realign", "a": 1, "b": 20}, {"op": "clubswap", "mlb": 4, "club": 40},
                     {"op": "levelswap", "a": 41, "b": 100}):
            self.rec(**step)
            self.assertNotEqual(self.read(), table())
            self.rec(**step)
            self.assertEqual(self.read(), table())

    def test_club_without_colours(self):
        self.rec(op="clubswap", mlb=4, club=119)
        self.assertEqual((self.at(4), self.at(119)), (col(4), col(4)))

    def test_farm(self):
        a = farm.AFFILIATES["aaa"]
        self.rec(op="farm", wanted={"aaa": {"5": a[7], "7": a[5]}})
        self.assertEqual((self.at(a[5]), self.at(a[7])), (col(a[7]), col(a[5])))

    def test_picked_colours_move_with_the_team(self):
        pick = lambda v: self.rec(op="branding", index=13, action="colors", value=v)
        pick({"main": ["#112233", "#ffee00"]})
        pick({"cc": ["#00704D", "#46AAD7"]})
        pick({"main": ["#1e392c", "#ffee00"]})
        d = self.read()
        o = T._row("main", 13)
        self.assertEqual(d[o:o + 16].hex(), "1e392cffffee00ff0000000100000000")
        steps = league.load(self.romfs)["steps"]
        self.assertEqual([s["value"] for s in steps], [{"cc": ["#00704D", "#46AAD7"], "main": ["#1e392c", "#ffee00"]}])
        self.rec(op="realign", a=13, b=0)
        self.assertEqual((self.at(0), self.at(0, "cc")), (["#1e392c", "#ffee00"], ["#00704d", "#46aad7"]))
        self.assertEqual(T._replay(table(), league.load(self.romfs)["steps"]), self.read())
        league.check(json.loads(json.dumps(league.export(self.romfs, "L", "x"))))

    def test_league_from_before_colours_moved(self):
        j = league.load(self.romfs)
        j["steps"] = [{"op": "realign", "a": 3, "b": 9}]
        league._store(self.romfs, j)
        self.rec(op="realign", a=9, b=11)
        self.assertEqual([self.at(s) for s in (3, 9, 11)], [col(9), col(11), col(3)])

    def test_another_tools_edit_is_kept(self):
        self.rec(op="realign", a=3, b=9)
        d = bytearray(self.read())
        T._put(d, "cc", 13, ["#00704d", "#46aad7"])
        self.write(bytes(d))
        self.rec(op="realign", a=3, b=13)
        self.assertEqual((self.at(3, "cc"), self.at(13), self.at(9)), (["#00704d", "#46aad7"], col(9), col(3)))

    def test_restore(self):
        self.rec(op="realign", a=3, b=9)
        gamefiles.restore_stock(self.romfs)
        self.assertEqual(self.read(), table())

    def test_unknown_table_is_left_alone(self):
        for d in (b"", table() + b"\0", bytes(T.SIZE)):
            self.write(d)
            self.assertEqual(T.colors(self.romfs), {})
            self.rec(op="realign", a=3, b=9)
            self.assertEqual(self.read(), d)

    def test_bad_values(self):
        for v in (None, {}, {"main": ["red", "#000000"]}, {"main": ["#000000"]}, {"other": ["#000000"] * 2}):
            with self.assertRaises(ValueError):
                T.check(v)


if __name__ == "__main__":
    unittest.main()
