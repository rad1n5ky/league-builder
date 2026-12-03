import unittest

from fmlib import franchise as F
from fmlib.parks import DEFAULT_PARKS


class SwapRegions(unittest.TestCase):
    def test_exchange_and_undo(self):
        raw = bytearray(b"aaBBccDD")
        regions = [(0, 2), (2, 4), (4, 6), (6, 8)]
        F._swap_regions(raw, regions, {1: 3, 3: 1})
        self.assertEqual(raw, bytearray(b"aaDDccBB"))
        F._swap_regions(raw, regions, {1: 3, 3: 1})
        self.assertEqual(raw, bytearray(b"aaBBccDD"))

    def test_unequal_sizes_refused_untouched(self):
        raw = bytearray(b"aaBBBcc")
        with self.assertRaises(Exception):
            F._swap_regions(raw, [(0, 2), (2, 5), (5, 7)], {0: 1, 1: 0})
        self.assertEqual(raw, bytearray(b"aaBBBcc"))


class DefaultParks(unittest.TestCase):
    def test_table(self):
        self.assertEqual(len(DEFAULT_PARKS), 154)
        self.assertEqual(DEFAULT_PARKS[:30], list(range(30)))
        self.assertTrue(all(83 <= p <= 105 for p in DEFAULT_PARKS[35:95]))


if __name__ == "__main__":
    unittest.main()
