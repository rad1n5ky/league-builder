"""Tests build small fake databases and saves, so no game files are needed or committed."""
import hashlib
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fmlib.le90 import LE90File          # noqa: E402
from fmlib.save import FranchiseSave, SaveError  # noqa: E402
from fmlib.teams import Teams            # noqa: E402

FIELDS = [("CITY_NAME", 1, 20), ("TEAM_NAME", 1, 20), ("SHORT_NAME", 1, 5), ("LEAGUE_INX", 1, 1),
          ("DIVISION_INX", 1, 1), ("TEAM_INX", 4, 1), ("LONGITUDE", 1, 1), ("DATA_8_BIT", 1, 1),
          ("CUSTOM_TYPE", 1, 1), ("AUDIO_LOCATION", 2, 1), ("AUDIO_NAME", 2, 1),
          ("STADIUM_LASTGEN", 2, 1), ("STADIUM_NEXTGEN", 2, 1), ("YEAR_EDITED", 2, 1)]


def fake_db(teams):
    desc = b"D_TEAM_PROF".ljust(16, b"\0") + struct.pack("<II", 4 + 32 * len(FIELDS), len(FIELDS))
    for i, (n, elem, cnt) in enumerate(FIELDS):
        desc += n.encode().ljust(22, b"\0") + struct.pack("<5H", i, elem, cnt, elem * cnt, 0)
    rows = b""
    for i, (city, name, short, park) in enumerate(teams):
        vals = {"CITY_NAME": city.encode().ljust(20, b"\0"), "TEAM_NAME": name.encode().ljust(20, b"\0"),
                "SHORT_NAME": short.encode().ljust(5, b"\0"), "TEAM_INX": struct.pack("<I", i),
                "AUDIO_LOCATION": struct.pack("<H", 1167), "AUDIO_NAME": struct.pack("<H", 2129),
                "STADIUM_LASTGEN": struct.pack("<H", park), "STADIUM_NEXTGEN": struct.pack("<H", park)}
        for n, elem, cnt in FIELDS:
            rows += vals.get(n, b"\0" * (elem * cnt))
    data = b"D_TEAM_PROF".ljust(16, b"\0") + struct.pack("<I", len(teams)) + rows
    return b"LE90" + struct.pack("<I", len(desc)) + b"[DESC]" + desc + b"[DATA]" + data


def fake_save(folder, teams):
    os.makedirs(folder, exist_ok=True)
    packed = zlib.compress(fake_db(teams) + b"\0" * 4096)
    info = b"Test save".ljust(128, b"\0") + struct.pack("<II", 1, 0) + hashlib.sha256(packed).digest()
    for name, data in (("SAVE_000", packed), ("SAVEINFO", info)):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)


TEAMS = [("Seattle", "Mariners", "SEA", 13), ("Arizona", "Diamondbacks", "AZ", 25)]


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, "FRANTEST")
        fake_save(self.folder, TEAMS)

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_teams(self):
        t = Teams(FranchiseSave(self.folder).db).find("AZ")
        self.assertEqual((t.full, t.park, t.audio_location), ("Arizona Diamondbacks", 25, 1167))

    def test_park_edit_changes_only_park_bytes(self):
        s = FranchiseSave(self.folder)
        before = bytes(s.db.raw)
        teams = Teams(s.db)
        teams.set(teams.find("AZ"), park=66)
        s.write()
        s2 = FranchiseSave(self.folder)
        self.assertEqual(Teams(s2.db).find("AZ").park, 66)
        changed = [i for i, (a, b) in enumerate(zip(before, s2.db.raw)) if a != b]
        self.assertEqual(len(changed), 2)

    def test_rename_and_limits(self):
        s = FranchiseSave(self.folder)
        teams = Teams(s.db)
        teams.set(teams.find("SEA"), city="Montreal", name="Expos", short="MON")
        self.assertEqual(teams.find("MON").full, "Montreal Expos")
        with self.assertRaises(ValueError):
            teams.set(teams.find("MON"), short="TOOLONG")

    def test_bad_checksum_refused(self):
        with open(os.path.join(self.folder, "SAVEINFO"), "r+b") as f:
            f.seek(0x88)
            f.write(b"\0" * 32)
        with self.assertRaises(SaveError):
            FranchiseSave(self.folder)

    def test_backup(self):
        dest = FranchiseSave(self.folder).backup(os.path.join(self.tmp.name, "backups"))
        self.assertTrue(os.path.exists(os.path.join(dest, "SAVE_000")))

    def test_parent_folder_and_wrong_kind(self):
        parent = self.tmp.name
        self.assertEqual(FranchiseSave(parent).folder, os.path.normpath(self.folder))
        other = os.path.join(parent, "PLYA0001")
        fake_save(other, TEAMS)
        with self.assertRaises(SaveError):
            FranchiseSave(other)

    def test_parent_ignores_backup_copies(self):
        newer = os.path.join(self.tmp.name, "FRANTEST_backups", "FRANTEST_20990101-000000")
        fake_save(newer, TEAMS)
        self.assertEqual(FranchiseSave(self.tmp.name).folder, os.path.normpath(self.folder))

    def test_le90_roundtrip(self):
        db = LE90File(fake_db(TEAMS))
        self.assertEqual(len(db.table("D_TEAM_PROF").rows), 2)


if __name__ == "__main__":
    unittest.main()
