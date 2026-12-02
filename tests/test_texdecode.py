"""BC7 decoding checked against reference output (from Pillow) for one real game block of each mode, so the
plain-Python decoder stays exact without needing Pillow."""
import os
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fmlib import texdecode as T   # noqa: E402

CASES = [
    (0, "f3f9ddeae1f3ece735b1463ff603207f",
     "ffffffffefb7c5ffc60031ffc60031fffffffffff5d2d9ffe794a5ffe794a5ffffffffffffffffffffffffffffffffff69799aff5a6b8cff5a6b8cff69799aff"),
    (1, "5e3f2c58bfcc6c3f6d89430007800330",
     "ffffffff385576ff0a325aff0a325affffffffffc3cbd3ff0a325aff0a325affffffffffffffffff5a6e8bff0a325affffffffffffffffffcbd2d9ff0a325aff"),
    (2, "547e7f3484df6335e6f779d7022c0000",
     "ffffffffffffffffffffffffffffffffa5adbdff97a2b2ff7b8c9cff7b8c9cff08315aff08315aff08315aff08315aff08315aff08315aff08315aff08315aff"),
    (3, "c8142484162684b9b5642d22e1010000",
     "0a305aff0a305aff244264ff5a6e88ff0a305aff09315bff09315bff09315bff09315bff09315bff09315bff09315bff09315bff09315bff09315bff09315bff"),
    (4, "903ffdf5dfcfca010000000000007097",
     "ffffffffffffffe6ffffffcbffffffb2ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff4a5a7bff63718eff7d88a0ff96a0b3ff"),
    (5, "20ffd71ff72f42fe030000c8f9ffffff",
     "ffffff90ffffffdbffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffcad0d9ff939fb1ff5e708bff"),
    (6, "c0ffffffffff0141010000000000df79",
     "fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00fefefe00ffffff83ffffff71ffffff4efefefe3d"),
    (7, "80ceff1ffffff3ff5f3ff07fcb010016",
     "ffffff7dfefefe54fcfcfc29fbfbfb00ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffc7cfd7ffd9dfe4ffffffffffffffffff"),
]


class BC7(unittest.TestCase):
    def test_every_mode(self):
        self.assertEqual(sorted(m for m, _, _ in CASES), list(range(8)))
        for mode, block, want in CASES:
            got = bytes(v for px in T.bc7_block(bytes.fromhex(block)) for v in px)
            self.assertEqual(got.hex(), want, f"mode {mode}")


class LZ4(unittest.TestCase):
    def test_literals_and_overlapping_match(self):
        # "ab" then a 6-byte match at distance 2 -> "abababab"
        src = bytes([0x22]) + b"ab" + bytes([2, 0])
        self.assertEqual(T.lz4_block(src, 8), b"abababab")


class PNG(unittest.TestCase):
    def test_png_round_trip(self):
        rgba = bytes(range(16))
        data = T.to_png(2, 2, rgba)
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        idat = data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8]
        rows = zlib.decompress(idat)
        self.assertEqual(rows, b"\0" + rgba[:8] + b"\0" + rgba[8:])


if __name__ == "__main__":
    unittest.main()
