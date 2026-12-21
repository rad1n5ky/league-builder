"""The create-a-player head reader. Needs the game's AND/CREATEPLAYER/CREATEPLAYERHEAD_2017 files: set LB_HEAD_ROMFS
to a romfs folder holding them; without one only the slider table is checked."""
import base64
import os
import struct
import unittest

from fmlib import coaches, head3d

ROMFS = os.environ.get("LB_HEAD_ROMFS", "")


class Table(unittest.TestCase):
    def test_sliders_are_face_sliders(self):
        self.assertTrue(set(head3d.SLIDERS) <= set(coaches.FACE))
        self.assertTrue(set(head3d.DEFAULT) >= set(head3d.SLIDERS))


@unittest.skipUnless(ROMFS and head3d.files(ROMFS), "no game head files to test with")
class Head(unittest.TestCase):
    def test_build(self):
        b = head3d.build(ROMFS)
        self.assertEqual([m["name"] for m in b["meshes"]][0], "head01 (1)")
        self.assertEqual(len(b["presets"]), 169)
        for spec in head3d.SLIDERS.values():
            for n in spec:
                self.assertIn(n, b["shapes"])
        # every moved vertex exists, and a jaw shape moves the lower face
        pos = base64.b64decode(b["meshes"][0]["pos"])
        n = len(pos) // 12
        e = next(x for x in b["shapes"]["JawSquare"] if x["mesh"] == 0)
        idx = struct.unpack("<%dH" % (len(base64.b64decode(e["idx"])) // 2), base64.b64decode(e["idx"]))
        self.assertLess(max(idx), n)
        ys = [struct.unpack_from("<f", pos, 12 * i + 4)[0] for i in idx]
        self.assertLess(sum(ys) / len(ys), 0.45)


if __name__ == "__main__":
    unittest.main()
