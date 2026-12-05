import json
import os
import tempfile
import unittest

from fmlib import branding, gamefiles
from fmlib import uniforms as U


def _unis():
    return {"count": 4, "uniforms": [
        {"teamabb": "SEA", "gameid": 13, "assetname": "home", "id": 1, "unitype": 0, "home_away": 1,
         "dpy_name": "Home", "teamname": "Seattle Mariners", "uniform_path": "AL/SEA", "hideInFE": 0},
        {"teamabb": "SEA", "gameid": 13, "assetname": "away", "id": 2, "unitype": 0, "home_away": 0,
         "dpy_name": "Road", "teamname": "Seattle Mariners", "uniform_path": "AL/SEA", "hideInFE": 0},
        {"teamabb": "CUB", "gameid": 200, "assetname": "home", "id": 3, "unitype": 0, "home_away": 1,
         "dpy_name": "Home", "teamname": "Cuba Cuba", "uniform_path": "WBC/POOL1/CUB", "hideInFE": 0},
        {"teamabb": "NEWORL", "gameid": 160, "assetname": "home", "id": 4, "unitype": 0, "home_away": 1,
         "dpy_name": "Home", "teamname": "New Orleans  Pinheads", "uniform_path": "MINIS/NEWORL", "hideInFE": 1}]}


class UniformSets(unittest.TestCase):
    def setUp(self):
        self.romfs = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.romfs, "FRONTEND", "UNIFORMS"))
        U.dump(_unis(), os.path.join(self.romfs, *U.UNIS))
        U.dump({"count": 1, "uni_rules": [{"teamid": 13, "uni_id": 1, "pants_id": 1, "cap_id": 1}]},
               os.path.join(self.romfs, *U.RULES))
        self._backup = gamefiles.backup
        gamefiles.backup = lambda romfs, rels: None

    def tearDown(self):
        gamefiles.backup = self._backup

    def test_sources_are_outside_the_franchise(self):
        names = [s["label"] for s in branding.uniform_set_sources(self.romfs)]
        self.assertEqual(names, ["Cuba", "New Orleans Pinheads"])

    def test_replace(self):
        r = branding.use_uniform_set(self.romfs, 13, 200, "replace")
        self.assertEqual((r["added"], r["rules"]), (1, 1))
        unis = U.load(os.path.join(self.romfs, *U.UNIS))
        mine = U.owned(unis, 13)
        new = [u for u in mine if u["uniform_path"] == "WBC/POOL1/CUB"]
        self.assertEqual([(u["unitype"], u["assetname"]) for u in new], [(0, "home")])
        self.assertTrue(all(u["unitype"] == 1 for u in mine if u["uniform_path"] == "AL/SEA"))
        self.assertEqual(len(U.owned(unis, 200)), 1)                  # the set keeps its own
        self.assertEqual(unis["count"], 5)

    def test_add_shows_hidden_sets(self):
        branding.use_uniform_set(self.romfs, 13, 160, "add")
        new = [u for u in U.owned(U.load(os.path.join(self.romfs, *U.UNIS)), 13) if u["uniform_path"] == "MINIS/NEWORL"]
        self.assertEqual((new[0]["unitype"], new[0]["hideInFE"], new[0]["dpy_name"]), (1, 0, "New Orleans Pinheads Home"))


if __name__ == "__main__":
    unittest.main()
