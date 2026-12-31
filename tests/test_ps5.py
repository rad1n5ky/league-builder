"""The PS5 version (FastballX): finding it, its saves, and changing its game files without touching the player's copy."""
import hashlib
import os
import struct
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fmlib import app, builds, created as CR, gamefiles, overlay   # noqa: E402
from fmlib.logofill import _put   # noqa: E402
from fmlib.logos import Pack   # noqa: E402
from fmlib.texdecode import decode, ps5_addresses   # noqa: E402
from fmlib.save import FranchiseSave, SaveError, SaveSlot, franchise_slots, save_root, save_slots   # noqa: E402
from test_save import TEAMS, fake_save   # noqa: E402


def to_ps5(folder):
    """What FastballX's own converter does with a Switch save."""
    with open(os.path.join(folder, "SAVEINFO"), "rb") as f:
        info = f.read()
    for name, data in (("TITLE", info[:info.index(b"\0") + 1]), ("META", info[136:])):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
    os.remove(os.path.join(folder, "SAVEINFO"))


class Ps5(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.top = os.path.join(t.name, "FastballX")
        self.app0 = os.path.join(self.top, "game", "app0")
        self.saves = os.path.join(self.top, "game", "_sd", "savedata")
        for d in (os.path.join(self.app0, "FRONTEND"), os.path.join(self.app0, "PS5"), self.saves):
            os.makedirs(d)
        for f in (("FastballX.exe",), ("game", "mlb26.exe"), ("game", "app0", "eboot.bin")):
            open(os.path.join(self.top, *f), "w").close()
        self.switch = os.path.join(t.name, "Fastball")
        os.makedirs(os.path.join(self.switch, "game", "romfs", "FRONTEND"))
        os.makedirs(os.path.join(self.switch, "game", "romfs", "NSW"))
        env = unittest.mock.patch.dict(os.environ, {"APPDATA": os.path.join(t.name, "appdata")})
        env.start()
        self.addCleanup(env.stop)

    def fran(self):
        f = os.path.join(self.saves, "FRAN00000000542F5A99")
        fake_save(f, TEAMS)
        to_ps5(f)
        return f

    def test_found_from_any_of_its_folders(self):
        for d in (self.top, os.path.join(self.top, "game"), self.app0):
            self.assertEqual(builds.find_data(d), self.app0)
            self.assertTrue(builds.is_ps5(builds.find_data(d)))
            self.assertEqual(builds.saves_folder(d), self.saves)
            self.assertEqual(app.find_game_exe(d), os.path.join(self.top, "FastballX.exe"))
        sw = builds.find_data(self.switch)
        self.assertEqual(sw, os.path.join(self.switch, "game", "romfs"))
        self.assertFalse(builds.is_ps5(sw))
        self.assertEqual(builds.saves_folder(self.switch), os.path.join(self.switch, "profile", "save"))

    def test_save_keeps_its_form(self):
        f = self.fran()
        self.assertEqual({save_root(d) for d in (self.top, os.path.join(self.top, "game"), self.saves, f)}, {self.saves})
        self.assertEqual(franchise_slots(self.saves), [f])
        s = FranchiseSave(self.saves)
        self.assertEqual((s.label, s.ps5), ("Test save", True))
        s.db.raw[-1] ^= 1
        s.info[:128] = b"New name".ljust(128, b"\0")
        s.write()
        self.assertEqual(sorted(os.listdir(f)), ["META", "SAVE_000", "TITLE"])
        rd = lambda n: open(os.path.join(f, n), "rb").read()
        self.assertEqual((rd("TITLE"), rd("META")), (b"New name\0", hashlib.sha256(rd("SAVE_000")).digest()))
        self.assertEqual(bytes(SaveSlot(f).db.raw), bytes(s.db.raw))
        with open(os.path.join(f, "META"), "wb") as h:
            h.write(b"\0" * 32)
        with self.assertRaises(SaveError):
            SaveSlot(f)

    def test_created_player_is_written_in_ps5_form(self):
        for root in (self.saves, self.top, os.path.join(self.top, "game")):
            out = CR.new_export(root, "female", {"first": "Ana", "last": "Davis"})["folder"]
            self.assertEqual(os.path.dirname(out), self.saves)
            self.assertEqual(sorted(os.listdir(out)), ["META", "SAVE_000", "TITLE"])
        self.assertEqual(len(save_slots(self.saves, "CPLY")), 3)
        got = CR.exports(self.saves)
        self.assertEqual({e["name"] for e in got}, {"Ana Davis"})
        CR.delete_export(self.saves, got[0]["folder"], os.path.join(self.top, "b"))
        self.assertEqual(len(CR.exports(self.saves)), 2)

    # ---- game files: only ever changed in FastballX's folder, never in the player's copy it links to
    def install(self):
        """An app0 of links to a player's copy, with a few files, and a check that the copy is as it was."""
        self.dump = os.path.join(os.path.dirname(self.top), "my copy")
        files = {"FRONTEND/STATS/A.BIN": b"stats", "FRONTEND/UNIFORMS/U.JSON": b"{}", "PS5/UI/ART/T.TEX": b"art",
                 "PS5/UI/DISPLAYTEXT/COMMON.PS5_EN": b"text", "PS5/AUDIO/P.TBL": b"calls", "CROSS/M/BG.BK2": b"film"}
        for name, data in files.items():
            p = os.path.join(self.dump, *name.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
        os.rmdir(os.path.join(self.app0, "FRONTEND"))
        for d in (("FRONTEND",), ("CROSS",), ("PS5", "UI"), ("PS5", "AUDIO")):
            overlay._link_folder(os.path.join(self.app0, *d), os.path.join(self.dump, *d))
        rows = sorted((n.encode(), len(d)) for n, d in files.items())
        with open(os.path.join(self.app0, overlay.FILELIST), "wb") as f:
            f.write(b"%d\0%d\0" % (len(rows), max(len(n) for n, _ in rows)) + b"".join(n + b"\0%d\0\r" % k for n, k in rows))
        self.files = files
        self.assertTrue(overlay.is_link(os.path.join(self.app0, "FRONTEND")))

    def here(self, *rel):
        with open(os.path.join(self.app0, *rel), "rb") as f:
            return f.read()

    def assert_copy_unchanged(self):
        for name, data in self.files.items():
            with open(os.path.join(self.dump, *name.split("/")), "rb") as f:
                self.assertEqual(f.read(), data, name)
        self.assertEqual(sum(len(fs) for _, _, fs in os.walk(self.dump)), len(self.files))

    def test_change_and_restore(self):
        self.install()
        listed = self.here(overlay.FILELIST)
        text, stats = ("NSW", "UI", "DISPLAYTEXT", "COMMON.NSW_EN"), ("FRONTEND", "STATS", "A.BIN")
        with gamefiles.action():
            gamefiles.backup(self.app0, [text, stats])
            gamefiles.save(builds.at(self.app0, *text), b"new text")
            gamefiles.save(builds.at(self.app0, *stats), b"STATS")
        self.assertEqual((self.here("PS5", "UI", "DISPLAYTEXT", "COMMON.PS5_EN"), self.here("FRONTEND", "STATS", "A.BIN")),
                         (b"new text", b"STATS"))
        self.assertEqual((self.here("PS5", "UI", "ART", "T.TEX"), self.here("FRONTEND", "UNIFORMS", "U.JSON")), (b"art", b"{}"))
        self.assertTrue(overlay.is_link(os.path.join(self.app0, "PS5", "UI", "ART")))      # only what's needed is opened
        self.assertTrue(overlay.is_link(os.path.join(self.app0, "CROSS")))
        self.assertIn(b"COMMON.PS5_EN\x008\0\r", self.here(overlay.FILELIST))
        self.assertEqual(sorted(gamefiles.changed_files(self.app0)), [stats, text])
        self.assert_copy_unchanged()
        with gamefiles.action():
            gamefiles.restore_stock(self.app0)
        self.assertEqual(overlay.close(self.app0), [])
        for d in (("FRONTEND",), ("PS5", "UI")):
            self.assertTrue(overlay.is_link(os.path.join(self.app0, *d)))
        self.assertEqual(self.here(overlay.FILELIST), listed)
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.app0))), ["_sd", "app0", "mlb26.exe"])
        self.assert_copy_unchanged()

    def test_nothing_is_written_behind_a_link(self):
        self.install()
        for rel in (("CROSS", "M", "BG.BK2"), ("PS5", "UI", "NEW.TEX")):
            with self.assertRaises(builds.ReadOnlyGame):
                gamefiles.save(os.path.join(self.app0, *rel), b"x")
        self.assert_copy_unchanged()

    def test_the_players_own_copy_is_refused(self):
        self.install()
        open(os.path.join(self.dump, "eboot.bin"), "w").close()
        self.assertTrue(builds.is_ps5(builds.find_data(self.dump)))
        with self.assertRaises(builds.ReadOnlyGame):
            gamefiles.backup(self.dump, [("FRONTEND", "STATS", "A.BIN")])
        with self.assertRaises(builds.ReadOnlyGame):
            gamefiles.save(os.path.join(self.dump, "FRONTEND", "STATS", "A.BIN"), b"x")
        os.remove(os.path.join(self.dump, "eboot.bin"))
        self.assert_copy_unchanged()

    def test_added_files_and_someone_elses(self):
        self.install()
        new = ("NSW", "UNIFORMS", "LB", "X", "UNIFORM.TEX")
        os.makedirs(os.path.join(self.dump, "PS5", "UNIFORMS"))
        overlay._link_folder(os.path.join(self.app0, "PS5", "UNIFORMS"), os.path.join(self.dump, "PS5", "UNIFORMS"))
        with gamefiles.action():
            gamefiles.open_for(self.app0, [new])
            gamefiles.save(builds.at(self.app0, *new), b"kit")
            gamefiles.record_added(self.app0, [new])
        self.assertIn(b"PS5/UNIFORMS/LB/X/UNIFORM.TEX\x003\0\r", self.here(overlay.FILELIST))
        self.assertTrue(self.here(overlay.FILELIST).startswith(b"7\0"))
        with gamefiles.action():
            gamefiles.restore_stock(self.app0)
        self.assertEqual(overlay.close(self.app0), [])
        self.assertTrue(self.here(overlay.FILELIST).startswith(b"6\0"))
        with gamefiles.action():                                   # another tool's file keeps its folder open
            gamefiles.backup(self.app0, [("FRONTEND", "STATS", "A.BIN")])
        with open(os.path.join(self.app0, "FRONTEND", "STATS", "THEIRS.TXT"), "w"):
            pass
        self.assertEqual(overlay.close(self.app0), ["FRONTEND", "FRONTEND/STATS"])
        self.assert_copy_unchanged()

    def test_interrupted(self):
        self.install()
        with unittest.mock.patch.object(overlay.os, "rename", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                overlay.prepare(self.app0, [("FRONTEND", "STATS", "A.BIN")])
        self.assertFalse(os.path.exists(os.path.join(self.app0, "FRONTEND")))
        overlay.recover(self.top)
        self.assertEqual(self.here("FRONTEND", "STATS", "A.BIN"), b"stats")
        self.assertEqual(overlay.close(self.app0), [])
        self.assertTrue(overlay.is_link(os.path.join(self.app0, "FRONTEND")))
        self.assert_copy_unchanged()

    def test_links_made_again_meanwhile(self):
        """FastballX set up again (or its links put back) while changes are in: our note of opened folders is out of date."""
        self.install()
        rels = [("FRONTEND", "STATS", "A.BIN"), ("NSW", "UI", "ART", "T.TEX")]
        for again in (lambda: overlay.close(self.app0), lambda: overlay.recover(self.top),
                      lambda: gamefiles.restore_stock(self.app0) and overlay.close(self.app0),
                      lambda: gamefiles.backup(self.app0, rels)):
            gamefiles.backup(self.app0, rels)
            gamefiles.save(builds.at(self.app0, *rels[0]), b"changed")
            for d in (("FRONTEND",), ("PS5", "UI")):
                p = os.path.join(self.app0, *d)
                overlay._remove(p)
                overlay._link_folder(p, os.path.join(self.dump, *d))
            again()
            self.assert_copy_unchanged()
            self.assertEqual(self.here("FRONTEND", "STATS", "A.BIN"), b"stats")
            overlay.close(self.app0)
            self.assert_copy_unchanged()
            self.assertFalse(overlay.opened(self.app0))

    def test_another_tools_file_is_copied_not_shared(self):
        """A kit's own file in the install becomes our stock copy; writing to it in place mustn't change that copy."""
        self.install()
        rel = ("FRONTEND", "UNIFORMS", "U.JSON")
        overlay.prepare(self.app0, [rel])
        kit = os.path.join(self.app0, *rel)
        os.remove(kit)
        with open(kit, "wb") as f:
            f.write(b"kit")
        gamefiles.backup(self.app0, [rel])
        with open(kit, "r+b") as f:
            f.write(b"KIT")
        with open(os.path.join(gamefiles.originals_root(self.app0), *rel), "rb") as f:
            self.assertEqual(f.read(), b"kit")
        self.assert_copy_unchanged()

    def test_each_install_has_its_own_stock_copies(self):
        other = os.path.join(os.path.dirname(self.top), "Second", "game", "app0")
        os.makedirs(os.path.join(other, "PS5"))
        self.assertNotEqual(gamefiles.originals_root(self.app0), gamefiles.originals_root(other))
        self.assertEqual(gamefiles.originals_root(self.switch), gamefiles.originals_root())

    def test_imported_uniform_goes_where_the_game_looks(self):
        import json
        from fmlib import uniimport as I
        self.install()
        os.makedirs(os.path.join(self.dump, "FRONTEND", "UNIFORMS"), exist_ok=True)
        uni = {"id": 1, "gameid": 13, "unitype": 0, "home_away": 1, "assetname": "home", "uniform_path": "AL/SEA", "dpy_name": "Home"}
        with open(os.path.join(self.dump, "FRONTEND", "UNIFORMS", "MLBUNIS.JSON"), "w") as f:
            json.dump({"count": 1, "uniforms": [uni]}, f)
        for d, names in (("UNIFORMS", ("UNIFORM.TEX", "CAPHELMET.TEX", "PANTS.TEX", "DECALS.TEX")), ("UNIFORMS25", ("UNIFORM.TEX", "PANTS.TEX"))):
            p = os.path.join(self.dump, "PS5", d, "AL", "SEA", "HOME")
            os.makedirs(p)
            for n in names:
                with open(os.path.join(p, n), "wb") as f:
                    f.write(f"{d} {n}".encode())
            overlay._link_folder(os.path.join(self.app0, "PS5", d), os.path.join(self.dump, "PS5", d))
        src = os.path.join(I.store(), "abcdef0123")
        os.makedirs(src)
        for n in ("UNIFORM.TEX", "CAPHELMET.TEX"):
            with open(os.path.join(src, n), "wb") as f:
                f.write(b"mine " + n.encode())
        entries = {"jersey-color": 0}
        with unittest.mock.patch.object(I, "Pack", lambda _: unittest.mock.Mock(ps5=True, entries=entries)):
            with self.assertRaises(ValueError):                    # the old layout, from PS5/UNIFORMS
                I.install(self.app0, 13, "abcdef0123", "Mine", "alth")
            entries["chestdecal-color"] = 1
            with gamefiles.action():
                I.install(self.app0, 13, "abcdef0123", "Mine", "alth")
        at = ("LB", "ABCDEF0123", "XABCDALTH")
        got = {(d, n): self.here("PS5", d, *at, n) for d in ("UNIFORMS", "UNIFORMS25") for n in os.listdir(os.path.join(self.app0, "PS5", d, *at))}
        self.assertEqual(got, {("UNIFORMS25", "UNIFORM.TEX"): b"mine UNIFORM.TEX", ("UNIFORMS25", "PANTS.TEX"): b"UNIFORMS25 PANTS.TEX",
                               ("UNIFORMS", "CAPHELMET.TEX"): b"mine CAPHELMET.TEX", ("UNIFORMS", "UNIFORM.TEX"): b"UNIFORMS UNIFORM.TEX",
                               ("UNIFORMS", "PANTS.TEX"): b"UNIFORMS PANTS.TEX", ("UNIFORMS", "DECALS.TEX"): b"UNIFORMS DECALS.TEX"})
        self.assertFalse(os.path.exists(os.path.join(self.dump, "PS5", "UNIFORMS25", "LB")))
        with open(os.path.join(self.app0, overlay.FILELIST), "rb") as f:
            self.assertIn(b"PS5/UNIFORMS25/LB/ABCDEF0123/XABCDALTH/UNIFORM.TEX\0", f.read())
        gamefiles.restore_stock(self.app0)
        self.assertEqual(overlay.close(self.app0), [])

    def test_names(self):
        self.assertEqual(builds.rel_in(self.app0, ("NSW", "UI", "GAMECOLORS.NSW")), ("PS5", "UI", "GAMECOLORS.PS5"))

    def test_pack(self):
        """Two logos in the PS5 layout: tiling, a shared image given its own place again, size kept."""
        n, size = 3, 64 * 64
        d = bytearray(b"TX12PS5\0" + struct.pack("<6I", 12, size * n, size * n, n, 0x50, 0) + bytes(0x140 * n + 0x20))
        first = len(d)
        for k in range(n):
            o = 0x20 + 0x140 * k
            d[o + 0x10:o + 0x15] = b"logo%d" % k
            struct.pack_into("<HH", d, o + 0x64, 64, 64)
            struct.pack_into("<II", d, o + 0xD0, size, size)
            struct.pack_into("<IHHH", d, o + 0x134, first + size * k, 256, 0, 0x16)
            d += bytes([k + 1]) * size
        path = os.path.join(self.top, "T.TEX")
        with open(path, "wb") as f:
            f.write(d)
        p = Pack(path)
        self.assertTrue(p.ps5)
        p.copy_image("logo0", "logo1")
        self.assertEqual(p.data("logo1"), p.data("logo0"))
        red = bytes((200, 30, 30, 255)) * 32 + bytes((20, 40, 220, 255)) * 32
        _put(p, "logo1", 64, 64, red * 64)
        self.assertEqual((p.data("logo0")[0], p.data("logo2")[0], len(p.d)), (1, 3, len(d)))
        w, h, px = decode(p, "logo1")
        self.assertTrue(all(abs(a - b) < 4 for a, b in zip(px[:4] + px[60 * 4:61 * 4], (200, 30, 30, 255, 20, 40, 220, 255))))
        self.assertEqual(sorted(ps5_addresses(16, 16)), list(range(0, size, 16)))
        self.assertEqual(list(ps5_addresses(16, 16))[:6], [0, 64, 128, 192, 256, 320])


if __name__ == "__main__":
    unittest.main()
