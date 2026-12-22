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


if __name__ == "__main__":
    unittest.main()
