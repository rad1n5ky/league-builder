"""Write images back into the game's TX12NSW texture packs (uniforms, caps, pants), in plain Python + numpy.

An entry's image data is a run of LZ4 blocks (chunks) at the offset in 0x134. Each chunk's raw size,
compressed size and offset (relative to 0x134) sit in the entry:

    0xD0/0xD4            chunk 0: the top mip level (offset 0); every level when there is no chunk 1
    0xE4/0xE8/0xEC       chunk 1: the next mip level, or all the rest when there is no chunk 2
    0xF8/0xFC/0x100      chunk 2: the remaining mip levels, packed one after another
    0x10C/0x110/0x114    chunk 3: a separate small copy (size at 0xC4) with a single level

Every level is in the Switch block-linear layout with its own block height (texdecode.block_addresses),
so the packed levels need no padding beyond their GOB rows. Writing an image replaces all four chunks: the
new data is appended to the pack and the entry pointed at it, the way Mod The Show Manager does it (it
leaves the hashes alone too, and the game is fine with that).

Formats: 0x7 BC3 (most uniform textures) and 0xd BC1. Reading uses the same chunk table.
"""
from __future__ import annotations

import struct

try:                    # numpy is only needed to encode images; blanking and LZ4 work without it
    import numpy as np
except ImportError:     # the packaged app has no numpy
    np = None

from .logos import Pack
from .texdecode import block_addresses, lz4_block

BC3, BC1, RGBA8, BC7 = 0x7, 0xd, 0x2, 0x16
BPB = {BC3: 16, BC1: 8}
BLOCK_BYTES = {BC3: 16, BC1: 8, BC7: 16}
WRITABLE = (BC3, BC1, BC7, RGBA8)
CHUNKS = ((0xD0, 0xD4, None), (0xE4, 0xE8, 0xEC), (0xF8, 0xFC, 0x100), (0x10C, 0x110, 0x114))


# ---------- chunk table ----------
def chunks(pack: Pack, name: str) -> list[tuple[int, int, int]]:
    """(raw size, compressed size, offset relative to the entry's data) for chunks 0..3 (0s when unused)."""
    o = pack.entries[name.lower()]
    out = []
    for r, c, ro in CHUNKS:
        raw, comp = struct.unpack_from("<II", pack.d, o + r)
        rel = 0 if ro is None else struct.unpack_from("<I", pack.d, o + ro)[0]
        out.append((raw, comp, rel))
    return out


def small_size(pack: Pack, name: str) -> tuple[int, int]:
    return struct.unpack_from("<HH", pack.d, pack.entries[name.lower()] + 0xC4)


def _level_bytes(w: int, h: int, bpb: int) -> int:
    wb, hb = (w + 3) // 4, (h + 3) // 4
    return max(block_addresses_len(wb, hb, bpb), 512)


def block_addresses_len(wb: int, hb: int, bpb: int) -> int:
    from .texdecode import _block_height
    bh = _block_height(hb)
    gobs_x = (wb * bpb + 63) // 64
    rows = (hb + 8 * bh - 1) // (8 * bh)
    return gobs_x * rows * bh * 512


def levels(w: int, h: int, n: int) -> list[tuple[int, int]]:
    out = []
    for _ in range(n):
        out.append((w, h))
        w, h = max(1, w // 2), max(1, h // 2)
    return out


# ---------- BC decode (numpy) ----------
def _565(c):
    c = c.astype(np.int32)
    return np.stack([((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31], -1)


def _decode_blocks(blocks: np.ndarray, fmt: int) -> np.ndarray:
    """blocks: (N, bpb) uint8 -> (N, 16, 4) uint8."""
    n = len(blocks)
    col = blocks[:, 8:] if fmt == BC3 else blocks
    c0 = col[:, 0].astype(np.int32) | col[:, 1].astype(np.int32) << 8
    c1 = col[:, 2].astype(np.int32) | col[:, 3].astype(np.int32) << 8
    e0, e1 = _565(c0), _565(c1)
    four = (c0 > c1) | (fmt == BC3)
    p2 = np.where(four[:, None], (2 * e0 + e1) // 3, (e0 + e1) // 2)
    p3 = np.where(four[:, None], (e0 + 2 * e1) // 3, 0)
    pal = np.stack([e0, e1, p2, p3], 1)                                   # N,4,3
    idx = np.frombuffer(col[:, 4:8].copy().tobytes(), "<u4").astype(np.int64)
    sel = (idx[:, None] >> (2 * np.arange(16))) & 3                       # N,16
    rgb = np.take_along_axis(pal, sel[..., None].repeat(3, -1), 1)
    a = np.full((n, 16), 255, np.int32)
    if fmt == BC1:
        a = np.where((~four[:, None]) & (sel == 3), 0, 255)
    else:
        a0, a1 = blocks[:, 0].astype(np.int32), blocks[:, 1].astype(np.int32)
        k = np.arange(1, 7)
        eight = (a0 > a1)[:, None]
        ip8 = ((7 - k) * a0[:, None] + k * a1[:, None]) // 7
        k5 = np.arange(1, 5)
        ip6 = ((5 - k5) * a0[:, None] + k5 * a1[:, None]) // 5
        ip6 = np.concatenate([ip6, np.zeros((n, 1), np.int32), np.full((n, 1), 255, np.int32)], 1)
        apal = np.concatenate([a0[:, None], a1[:, None], np.where(eight, ip8, ip6)], 1)
        bits = np.zeros(n, np.int64)
        for i in range(6):
            bits |= blocks[:, 2 + i].astype(np.int64) << (8 * i)
        asel = (bits[:, None] >> (3 * np.arange(16))) & 7
        a = np.take_along_axis(apal, asel, 1)
    return np.concatenate([rgb, a[..., None]], -1).astype(np.uint8)


def decode_level(raw: bytes, w: int, h: int, fmt: int) -> np.ndarray:
    bpb = BPB[fmt]
    wb, hb = (w + 3) // 4, (h + 3) // 4
    addr = np.fromiter(block_addresses(wb, hb, bpb), np.int64, wb * hb)
    buf = np.frombuffer(raw, np.uint8)
    blocks = buf[addr[:, None] + np.arange(bpb)]
    px = _decode_blocks(blocks, fmt).reshape(hb, wb, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(hb * 4, wb * 4, 4)
    return px[:h, :w]


def read(pack: Pack, name: str) -> np.ndarray:
    """Top mip level as an RGBA array (BC1, BC3, BC7, RGBA8)."""
    w, h, fmt = pack.info(name)
    raw0, comp0, _ = chunks(pack, name)[0]
    o = pack.entries[name.lower()]
    off = struct.unpack_from("<I", pack.d, o + 0x134)[0]
    raw = lz4_block(bytes(pack.d[off:off + comp0]), raw0)
    if fmt == BC7:
        from .texdecode import decode
        _, _, px = decode(pack, name)
        return np.frombuffer(bytes(px), np.uint8).reshape(h, w, 4).copy()
    if fmt == RGBA8:
        addr = np.fromiter(block_addresses(w, h, 4), np.int64, w * h)
        buf = np.frombuffer(raw, np.uint8)
        return buf[addr[:, None] + np.arange(4)].reshape(h, w, 4).copy()
    return decode_level(raw, w, h, fmt)


# ---------- BC encode (numpy) ----------
def _to565(c):
    c = np.clip(np.rint(c), 0, 255).astype(np.int32)
    return (c[..., 0] * 31 + 127) // 255 << 11 | (c[..., 1] * 63 + 127) // 255 << 5 | (c[..., 2] * 31 + 127) // 255


def _encode_color(px: np.ndarray) -> np.ndarray:
    """px: N,16,3 float -> N,8 uint8 (four-colour mode, c0 > c1)."""
    n = len(px)
    mean = px.mean(1, keepdims=True)
    d = px - mean
    cov = np.einsum("nki,nkj->nij", d, d)
    axis = np.ones((n, 3)) / np.sqrt(3)
    for _ in range(8):                                   # power iteration for the main axis
        axis = np.einsum("nij,nj->ni", cov, axis)
        axis /= np.linalg.norm(axis, axis=1, keepdims=True) + 1e-9
    t = np.einsum("nki,ni->nk", d, axis)
    lo = mean[:, 0] + axis * t.min(1)[:, None]
    hi = mean[:, 0] + axis * t.max(1)[:, None]
    c0, c1 = _to565(hi), _to565(lo)
    swap = c0 < c1
    c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    e0, e1 = _565(c0).astype(float), _565(c1).astype(float)
    pal = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)  # N,4,3
    dist = ((px[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)    # N,16,4
    sel = dist.argmin(-1)
    sel = np.where((c0 == c1)[:, None], 0, sel)
    idx = (sel.astype(np.int64) << (2 * np.arange(16))).sum(1)
    out = np.zeros((n, 8), np.uint8)
    out[:, 0], out[:, 1] = c0 & 255, c0 >> 8
    out[:, 2], out[:, 3] = c1 & 255, c1 >> 8
    for i in range(4):
        out[:, 4 + i] = (idx >> (8 * i)) & 255
    return out


def _encode_alpha(a: np.ndarray) -> np.ndarray:
    """a: N,16 float -> N,8 uint8 (eight-value mode, a0 > a1; flat blocks a0 == a1)."""
    n = len(a)
    a0 = np.clip(np.rint(a.max(1)), 0, 255).astype(np.int64)
    a1 = np.clip(np.rint(a.min(1)), 0, 255).astype(np.int64)
    k = np.arange(1, 7)
    pal = np.concatenate([a0[:, None], a1[:, None], ((7 - k) * a0[:, None] + k * a1[:, None]) // 7], 1)
    sel = np.abs(a[:, :, None] - pal[:, None, :]).argmin(-1)
    sel = np.where((a0 == a1)[:, None], 0, sel)
    bits = (sel.astype(np.int64) << (3 * np.arange(16))).sum(1)
    out = np.zeros((n, 8), np.uint8)
    out[:, 0], out[:, 1] = a0, a1
    for i in range(6):
        out[:, 2 + i] = (bits >> (8 * i)) & 255
    return out


BC7_W4 = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)


def _encode_bc7(px: np.ndarray) -> np.ndarray:
    """px: N,16,4 float -> N,16 uint8, BC7 mode 6 (one subset, RGBA 7.7.7.7 + p-bit endpoints, 4-bit indices)."""
    n = len(px)
    mean = px.mean(1, keepdims=True)
    d = px - mean
    cov = np.einsum("nki,nkj->nij", d, d)
    axis = np.ones((n, 4)) / 2
    for _ in range(8):
        axis = np.einsum("nij,nj->ni", cov, axis)
        axis /= np.linalg.norm(axis, axis=1, keepdims=True) + 1e-9
    t = np.einsum("nki,ni->nk", d, axis)
    ends = [np.clip(mean[:, 0] + axis * t.min(1)[:, None], 0, 255), np.clip(mean[:, 0] + axis * t.max(1)[:, None], 0, 255)]
    q, p = [], []
    for e in ends:                                    # 7 bits + a p-bit shared by the endpoint's channels
        best = None
        for pb in (0, 1):
            v7 = np.clip(np.rint((e - pb) / 2), 0, 127)
            err = (((v7 * 2 + pb) - e) ** 2).sum(1)
            if best is None:
                best = [v7, np.full(n, pb), err]
            else:
                m = err < best[2]
                best[0] = np.where(m[:, None], v7, best[0]); best[1] = np.where(m, pb, best[1]); best[2] = np.minimum(err, best[2])
        q.append(best[0].astype(np.int64)); p.append(best[1].astype(np.int64))
    e0 = (q[0] * 2 + p[0][:, None]).astype(np.float64)
    e1 = (q[1] * 2 + p[1][:, None]).astype(np.float64)
    w4 = np.array(BC7_W4, np.float64)
    pal = np.floor(((64 - w4)[None, :, None] * e0[:, None, :] + w4[None, :, None] * e1[:, None, :] + 32) / 64)
    idx = ((px[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1).argmin(-1)       # N,16
    flip = idx[:, 0] >= 8                              # the first index is stored in 3 bits: its top bit must be 0
    q0 = np.where(flip[:, None], q[1], q[0]); q1 = np.where(flip[:, None], q[0], q[1])
    p0 = np.where(flip, p[1], p[0]); p1 = np.where(flip, p[0], p[1])
    idx = np.where(flip[:, None], 15 - idx, idx)
    out = np.zeros((n, 16), np.uint8)
    bits = np.zeros((n, 2), np.uint64)                 # 128 bits as two 64-bit words, LSB first
    pos = [0]

    def put(v, nb):
        v = np.asarray(v, np.uint64)
        for i in range(nb):
            b = (v >> np.uint64(i)) & np.uint64(1)
            k = pos[0] + i
            bits[:, k // 64] |= b << np.uint64(k % 64)
        pos[0] += nb
    put(np.full(n, 64), 7)                             # mode 6
    for c in range(4):
        put(q0[:, c], 7); put(q1[:, c], 7)
    put(p0, 1); put(p1, 1)
    put(idx[:, 0], 3)
    for i in range(1, 16):
        put(idx[:, i], 4)
    for w_ in range(2):
        for b in range(8):
            out[:, w_ * 8 + b] = ((bits[:, w_] >> np.uint64(8 * b)) & np.uint64(255)).astype(np.uint8)
    return out


def encode_level(img: np.ndarray, fmt: int) -> bytes:
    """RGBA (h, w, 4) -> block-linear data for one level (BC1, BC3, BC7, RGBA8)."""
    h, w = img.shape[:2]
    if fmt == RGBA8:
        out = np.zeros(max(block_addresses_len(w, h, 4), 512), np.uint8)
        addr = np.fromiter(block_addresses(w, h, 4), np.int64, w * h)
        out[addr[:, None] + np.arange(4)] = np.clip(np.rint(img), 0, 255).astype(np.uint8).reshape(-1, 4)
        return out.tobytes()
    wb, hb = (w + 3) // 4, (h + 3) // 4
    pad = np.zeros((hb * 4, wb * 4, 4), np.float64)
    pad[:h, :w] = img
    if h % 4 or w % 4:                                   # repeat the edge into the padding
        pad[h:, :w] = pad[h - 1:h, :w]
        pad[:, w:] = pad[:, w - 1:w]
    px = pad.reshape(hb, 4, wb, 4, 4).transpose(0, 2, 1, 3, 4).reshape(hb * wb, 16, 4)
    if fmt == BC7:
        blocks = _encode_bc7(px)
    else:
        col = _encode_color(px[..., :3])
        blocks = np.concatenate([_encode_alpha(px[..., 3]), col], 1) if fmt == BC3 else col
    bpb = BLOCK_BYTES[fmt]
    out = np.zeros(block_addresses_len(wb, hb, bpb), np.uint8)
    addr = np.fromiter(block_addresses(wb, hb, bpb), np.int64, wb * hb)
    out[addr[:, None] + np.arange(bpb)] = blocks
    return out.tobytes()


def half(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    a = img.astype(np.float64)
    if w > 1:
        a = (a[:, 0:w - w % 2:2] + a[:, 1:w:2]) / 2
    if h > 1:
        a = (a[0:h - h % 2:2] + a[1:h:2]) / 2
    return a


def resize(img: np.ndarray, w: int, h: int) -> np.ndarray:
    from PIL import Image
    chans = [np.array(Image.fromarray(np.clip(np.rint(img[..., i]), 0, 255).astype(np.uint8)).resize((w, h), Image.BOX))
             for i in range(4)]
    return np.stack(chans, -1).astype(np.float64)


# ---------- LZ4 ----------
def lz4_compress(src: bytes) -> bytes:
    """Greedy LZ4 block compressor (hash of 4 bytes, one candidate)."""
    n = len(src)
    out = bytearray()
    table: dict[bytes, int] = {}
    anchor = i = 0
    limit = n - 12                                       # last 5 bytes are literals; matches end >= 5 before end

    def lenbytes(v):
        while v >= 255:
            out.append(255)
            v -= 255
        out.append(v)

    while i < limit:
        key = src[i:i + 4]
        cand = table.get(key)
        table[key] = i
        if cand is None or i - cand > 65535:
            i += 1
            continue
        m = 4
        end = n - 5
        while i + m < end and src[cand + m] == src[i + m]:
            m += 1
        ll, ml = i - anchor, m - 4
        out.append((min(ll, 15) << 4) | min(ml, 15))
        if ll >= 15:
            lenbytes(ll - 15)
        out += src[anchor:i]
        out += struct.pack("<H", i - cand)
        if ml >= 15:
            lenbytes(ml - 15)
        i += m
        anchor = i
    ll = n - anchor
    out.append(min(ll, 15) << 4)
    if ll >= 15:
        lenbytes(ll - 15)
    out += src[anchor:]
    return bytes(out)


# ---------- write ----------
def write(pack: Pack, name: str, img: np.ndarray) -> None:
    """Replace entry `name` with an RGBA image of the same size: all mip levels and the small copy are rebuilt."""
    if pack.ps5:
        raise ValueError("Not supported on the PS5 version.")
    w, h, fmt = pack.info(name)
    if fmt not in WRITABLE:
        raise ValueError(f"{name}: format {fmt:#x} not supported")
    if img.shape[:2] != (h, w):
        raise ValueError(f"{name}: image is {img.shape[1]}x{img.shape[0]}, the game's is {w}x{h}")
    nmip = pack.d[pack.entries[name.lower()] + 0x6C]
    sw, sh = small_size(pack, name)
    mips = [img.astype(np.float64)]
    for _ in levels(w, h, nmip)[1:]:
        mips.append(half(mips[-1]))
    small = encode_level(resize(img, sw, sh), fmt) if chunks(pack, name)[3][0] else b""
    _write_levels(pack, name, [encode_level(m, fmt) for m in mips], small)


def blank(pack: Pack, name: str) -> None:
    """Make entry `name` fully transparent (any block format: all-zero BC1/BC3/BC7 blocks decode to transparent
    black; BC7 treats them as the reserved mode, which the format defines as all zeros)."""
    w, h, fmt = pack.info(name)
    if fmt not in BLOCK_BYTES:
        raise ValueError(f"{name}: format {fmt:#x} not supported")
    if pack.ps5:
        if fmt != BC7 or pack.d[pack.entries[name.lower()] + 0x6C] != 1:
            raise ValueError(f"{name}: not supported on the PS5 version")
        return pack.place(name, bytes(pack.raw_size(name)))
    bpb = BLOCK_BYTES[fmt]
    nmip = pack.d[pack.entries[name.lower()] + 0x6C]
    zero = lambda lw, lh: bytes(max(block_addresses_len((lw + 3) // 4, (lh + 3) // 4, bpb), 512))
    enc = [zero(lw, lh) for lw, lh in levels(w, h, nmip)]
    if fmt == BC1:                                   # all-zero BC1 is opaque black: c0 == c1 == 0, index 3 = transparent
        enc = [bytes([0, 0, 0, 0, 255, 255, 255, 255]) * (len(e) // 8) for e in enc]
    sw, sh = small_size(pack, name)
    small = b""
    if chunks(pack, name)[3][0]:
        small = zero(sw, sh) if fmt != BC1 else bytes([0, 0, 0, 0, 255, 255, 255, 255]) * (zero(sw, sh).__len__() // 8)
    _write_levels(pack, name, enc, small)


def _write_levels(pack: Pack, name: str, enc: list[bytes], small: bytes) -> None:
    if pack.ps5:
        return pack.place(name, b"".join(enc))               # one level only, stored as it is
    o = pack.entries[name.lower()]
    old = chunks(pack, name)
    if old[2][0]:                                         # top, next, rest
        raws = [enc[0], enc[1], b"".join(enc[2:])]
    elif old[1][0]:                                       # top, rest
        raws = [enc[0], b"".join(enc[1:]), b""]
    else:                                                 # one chunk: every level
        raws = [b"".join(enc), b"", b""]
    raws.append(small)
    for k, (r, (oraw, _, _)) in enumerate(zip(raws, old)):
        if len(r) != oraw:
            raise ValueError(f"{name}: chunk {k} is {len(r)} bytes, the game's is {oraw}")

    first = min(struct.unpack_from("<I", pack.d, e + 0x134)[0] for e in pack.entries.values())
    pack.d.extend(b"\0" * (-len(pack.d) % 16))
    base = len(pack.d)
    for k, r in enumerate(raws):
        _, c_off, rel_off = CHUNKS[k]
        if not r:
            continue
        comp = lz4_compress(r)
        rel = len(pack.d) - base
        pack.d.extend(comp)
        pack.d.extend(b"\0" * (-len(pack.d) % 16))
        struct.pack_into("<I", pack.d, o + c_off, len(comp))
        if rel_off is not None:
            struct.pack_into("<I", pack.d, o + rel_off, rel)
    struct.pack_into("<I", pack.d, o + 0x134, base)
    struct.pack_into("<I", pack.d, 0x0C, len(pack.d) - first)
