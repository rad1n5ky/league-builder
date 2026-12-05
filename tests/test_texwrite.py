import random
import unittest

from fmlib import texwrite as W
from fmlib.texdecode import lz4_block

try:
    import numpy as np
except ImportError:          # the app doesn't need numpy; only the encoder tests do
    np = None


class TexWrite(unittest.TestCase):
    def test_lz4_roundtrip(self):
        rng = random.Random(1)
        data = bytes(rng.randrange(3) for _ in range(50000)) + b"\0" * 20000 + b"abc" * 999
        self.assertEqual(lz4_block(W.lz4_compress(data), len(data)), data)

    @unittest.skipUnless(np, "numpy not installed")
    def test_bc3_bc1_roundtrip(self):
        y, x = np.mgrid[0:64, 0:128]
        img = np.stack([x * 2, y * 4, (x + y) % 256, (x * 3) % 256], -1).astype(float)
        for fmt in (W.BC3, W.BC1):
            back = W.decode_level(W.encode_level(img, fmt), 128, 64, fmt).astype(float)
            self.assertLess(np.abs(back[..., :3] - img[..., :3]).mean(), 4)
            if fmt == W.BC3:
                self.assertLess(np.abs(back[..., 3] - img[..., 3]).mean(), 4)


if __name__ == "__main__":
    unittest.main()
