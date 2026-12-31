import json
import os
import tempfile
import unittest
import unittest.mock

from fmlib import gamefiles, paths


class BackupFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = unittest.mock.patch.dict(os.environ, {"APPDATA": self.at("appdata")})
        env.start()
        self.addCleanup(env.stop)
        self.game = self.at("game")
        os.makedirs(self.game)

    def at(self, *p):
        return os.path.join(self.tmp.name, *p)

    def pick(self, folder):
        got = paths.check_backup_folder(folder, [self.game, ""])
        with open(paths.settings_path(), "w", encoding="utf-8") as f:
            json.dump({"backup_folder": got}, f)
        return got

    def test_default_and_picked(self):
        own = paths.default_backup_root()
        self.assertEqual(paths.backup_root(), own)                       # no settings file yet
        self.assertEqual((self.pick(""), paths.backup_root()), ("", own))
        self.assertEqual(self.pick(own + os.sep), "")
        there = self.at("my backups")
        self.assertEqual((self.pick(f' "{there}" '), paths.backup_root()), (there, there))
        self.assertEqual(os.listdir(there), [])                          # the write test leaves nothing

    def test_refusals(self):
        for bad in ("backups", self.game, os.path.join(self.game, "profile", "save", "x")):
            with self.assertRaises(ValueError):
                paths.check_backup_folder(bad, [self.game])
        with open(self.at("file"), "w"):
            pass
        with self.assertRaises(ValueError):
            paths.check_backup_folder(self.at("file", "sub"), [self.game])

    def test_unreachable_folder_changes_nothing(self):
        there = self.at("usb")
        self.pick(there)
        os.rmdir(there)
        with open(there, "w"):                                           # can't be made again
            pass
        with self.assertRaisesRegex(OSError, "nothing was changed"):
            paths.backup_root()

    def test_game_files_and_older_backups(self):
        old = os.path.join(paths.default_backup_root(), "game-files", "20260101-000000")
        os.makedirs(old)
        for d, text in ((old, "stock"), (self.game, "modded")):
            with open(os.path.join(d, "A.BIN"), "w") as f:
                f.write(text)
        there = self.pick(self.at("elsewhere"))
        dest = gamefiles.backup(self.game, [("A.BIN",)])
        self.assertTrue(dest.startswith(there))
        with open(os.path.join(gamefiles.originals_root(), "A.BIN")) as f:
            self.assertEqual(f.read(), "stock")                          # still found in the old place

    def write(self, name, text):
        with open(os.path.join(self.game, name), "w") as f:
            f.write(text)

    def read(self, *p):
        with open(os.path.join(*p)) as f:
            return f.read()

    def test_one_backup_per_action(self):
        self.write("A.BIN", "0")
        self.write("B.BIN", "0")
        with gamefiles.action():
            for n in range(1, 5):
                dest = gamefiles.backup(self.game, [("A.BIN",)] + [("B.BIN",)] * (n > 2))
                self.write("A.BIN", str(n))
        self.assertEqual(os.listdir(os.path.dirname(dest)), [os.path.basename(dest)])
        self.assertEqual((self.read(dest, "A.BIN"), self.read(dest, "B.BIN")), ("0", "0"))

    def test_only_the_last_few_are_kept(self):
        root = os.path.join(paths.backup_root(), "game-files")
        mine = os.path.join(root, "my own copy")
        save = os.path.join(paths.backup_root(), "FRAN0000000000000001_20250101-000000")
        for d in (mine, save):
            os.makedirs(d)
        for n in range(1, 6):
            for tail in ("", "_added"):
                d = os.path.join(root, f"2025010{n}-000000{tail}")
                os.makedirs(d)
                with open(os.path.join(d, "OLD.BIN" if not tail else "ADDED.BIN"), "w") as f:
                    f.write(str(n))
        os.chmod(os.path.join(root, "20250101-000000", "OLD.BIN"), 0o400)
        self.write("A.BIN", "x")
        new = os.path.basename(gamefiles.backup(self.game, [("A.BIN",)]))
        self.assertEqual(sorted(os.listdir(root)), ["20250104-000000", "20250104-000000_added", "20250105-000000",
                                                    "20250105-000000_added", new, "my own copy"])
        stock = gamefiles.originals_root()
        self.assertEqual(self.read(stock, "OLD.BIN"), "1")                 # the oldest one was the stock copy
        self.assertEqual(sorted(os.listdir(stock)), ["A.BIN", "OLD.BIN"])  # added files have no stock copy
        self.assertGreater(gamefiles.clear_backups()["freed"], 0)
        self.assertEqual((os.listdir(root), os.path.isdir(save)), (["my own copy"], True))

    def test_three_actions_are_kept_from_the_start(self):
        self.write("A.BIN", "x")
        root = os.path.join(paths.backup_root(), "game-files")
        for n in range(1, 6):
            with unittest.mock.patch("time.strftime", return_value=f"2026010{n}-000000"):
                gamefiles.backup(self.game, [("A.BIN",)])
            self.assertEqual(len(os.listdir(root)), min(n, 3))
        self.assertEqual(sorted(os.listdir(root))[0], "20260103-000000")

    def test_failed_action_leaves_the_next_one_clean(self):
        self.write("A.BIN", "x")
        with self.assertRaises(RuntimeError):
            with gamefiles.action():
                gamefiles.backup(self.game, [("A.BIN",)])
                raise RuntimeError
        self.assertIsNone(gamefiles._action)


if __name__ == "__main__":
    unittest.main()
