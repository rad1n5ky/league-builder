"""The small BC7 encoder used to fill placeholder logos round-trips through the decoder."""
import random
import unittest

from fmlib.logofill import encode_block
from fmlib.texdecode import bc7_block


class EncodeBlock(unittest.TestCase):
    def test_transparent(self):
        self.assertEqual(bc7_block(encode_block([(0, 0, 0, 0)] * 16)), [(0, 0, 0, 0)] * 16)

    def test_two_colours_exact_enough(self):
        a, b = (200, 30, 60, 255), (20, 120, 100, 255)
        px = [a if i % 3 else b for i in range(16)]
        out = bc7_block(encode_block(px))
        for p, q in zip(px, out):
            self.assertLessEqual(max(abs(x - y) for x, y in zip(p, q)), 2)

    def test_gradient_close(self):
        random.seed(1)
        px = [(i * 16, 255 - i * 16, 128, 255) for i in range(16)]
        out = bc7_block(encode_block(px))
        err = sum(abs(x - y) for p, q in zip(px, out) for x, y in zip(p, q)) / 64
        self.assertLess(err, 6)


if __name__ == "__main__":
    unittest.main()
