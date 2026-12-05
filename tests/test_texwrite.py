import numpy as np

from fmlib import texwrite as W
from fmlib.texdecode import lz4_block


def test_lz4_roundtrip():
    data = bytes(np.random.RandomState(1).randint(0, 3, 50000).astype(np.uint8)) + b"\0" * 20000 + b"abc" * 999
    assert lz4_block(W.lz4_compress(data), len(data)) == data


def test_bc3_roundtrip():
    y, x = np.mgrid[0:64, 0:128]
    img = np.stack([x * 2, y * 4, (x + y) % 256, (x * 3) % 256], -1).astype(float)
    for fmt in (W.BC3, W.BC1):
        back = W.decode_level(W.encode_level(img, fmt), 128, 64, fmt).astype(float)
        assert np.abs(back[..., :3] - img[..., :3]).mean() < 4
        if fmt == W.BC3:
            assert np.abs(back[..., 3] - img[..., 3]).mean() < 4
