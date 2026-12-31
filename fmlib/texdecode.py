"""Decode a logo from the game's texture packs into a PNG the app can show, in plain Python (no extra installs).

The image data of a TX12NSW entry is an LZ4 block. Inside is BC7 (format 0x16) in the Switch's block-linear
(tiled) layout: 4x4-pixel blocks of 16 bytes, arranged in 512-byte GOBs stacked block_height GOBs high.
Only the top mip level is read. Read-only: nothing is written back to the game.
"""
from __future__ import annotations

import struct
import zlib

BC7 = 0x16


def lz4_block(src: bytes, size: int) -> bytes:
    dst = bytearray()
    i, n = 0, len(src)
    while i < n:
        tok = src[i]
        i += 1
        ll = tok >> 4
        if ll == 15:
            while True:
                b = src[i]
                i += 1
                ll += b
                if b != 255:
                    break
        dst += src[i:i + ll]
        i += ll
        if i >= n or len(dst) >= size:
            break
        off = src[i] | src[i + 1] << 8
        i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(dst) - off
        if off >= ml:
            dst += dst[start:start + ml]
        else:                                   # overlapping copy (a repeating run)
            for k in range(ml):
                dst.append(dst[start + k])
    return bytes(dst[:size])


def _block_height(hb: int) -> int:
    bh = 1
    while bh < 16 and bh * 8 < hb:
        bh *= 2
    return bh


def block_addresses(wb: int, hb: int, bpb: int = 16):
    """Byte offset of each block (row-major order) in a block-linear surface."""
    bh = _block_height(hb)
    gobs_x = (wb * bpb + 63) // 64
    for y in range(hb):
        base_y = (y // (8 * bh)) * gobs_x * bh + (y % (8 * bh)) // 8
        in_gob_y = ((y % 8) // 2) * 64 + (y % 2) * 16
        for x in range(wb):
            xb = x * bpb
            yield (base_y + (xb // 64) * bh) * 512 + ((xb % 64) // 32) * 256 + in_gob_y + ((xb % 32) // 16) * 32 + (xb % 16)


def ps5_addresses(wb: int, hb: int):
    """Byte offset of each 16-byte block (row-major order) on PS5: 256-byte tiles of 4x4 blocks, tile after tile, row
    after row; inside a tile the order is down, then across, by bits (y0 y1 x0 x1). Worked out by matching the blocks of
    all 227 logos in LOGO1-LOGO5 with the Switch version's, which are the same blocks."""
    across = (wb + 3) // 4
    for y in range(hb):
        for x in range(wb):
            yield ((y // 4) * across + x // 4) * 256 + ((x & 3) << 2 | y & 3) * 16


def addresses(pack, wb: int, hb: int):
    """The block order of a pack's 16-byte-block images."""
    return ps5_addresses(wb, hb) if pack.ps5 else block_addresses(wb, hb)


def image(pack, name: str) -> bytes:
    """An entry's top chunk, unpacked."""
    return pack.data(name) if pack.ps5 else lz4_block(pack.data(name), pack.raw_size(name))


# ---------- BC7 ----------
# per mode: subsets, partition bits, rotation bits, index-selection bit, colour bits, alpha bits,
#           endpoint p-bits, shared p-bits, index bits, second index bits
MODES = (
    (3, 4, 0, 0, 4, 0, 1, 0, 3, 0),
    (2, 6, 0, 0, 6, 0, 0, 1, 3, 0),
    (3, 6, 0, 0, 5, 0, 0, 0, 2, 0),
    (2, 6, 0, 0, 7, 0, 1, 0, 2, 0),
    (1, 0, 2, 1, 5, 6, 0, 0, 2, 3),
    (1, 0, 2, 0, 7, 8, 0, 0, 2, 2),
    (1, 0, 0, 0, 7, 7, 1, 0, 4, 0),
    (2, 6, 0, 0, 5, 5, 1, 0, 2, 0),
)
WEIGHTS = {
    2: (0, 21, 43, 64),
    3: (0, 9, 18, 27, 37, 46, 55, 64),
    4: (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64),
}
# which subset each pixel is in, per partition (read from a reference decoder)
P2 = (
    "0011001100110011", "0001000100010001", "0111011101110111", "0001001100110111", "0000000100010011", "0011011101111111",
    "0001001101111111", "0000000100110111", "0000000000010011", "0011011111111111", "0000000101111111", "0000000000010111",
    "0001011111111111", "0000000011111111", "0000111111111111", "0000000000001111", "0000100011101111", "0111000100000000",
    "0000000010001110", "0111001100010000", "0011000100000000", "0000100011001110", "0000000010001100", "0111001100110001",
    "0011000100010000", "0000100010001100", "0110011001100110", "0011011001101100", "0001011111101000", "0000111111110000",
    "0111000110001110", "0011100110011100", "0101010101010101", "0000111100001111", "0101101001011010", "0011001111001100",
    "0011110000111100", "0101010110101010", "0110100101101001", "0101101010100101", "0111001111001110", "0001001111001000",
    "0011001001001100", "0011101111011100", "0110100110010110", "0011110011000011", "0110011010011001", "0000011001100000",
    "0100111001000000", "0010011100100000", "0000001001110010", "0000010011100100", "0110110010010011", "0011011011001001",
    "0110001110011100", "0011100111000110", "0110110011001001", "0110001100111001", "0111111010000001", "0001100011100111",
    "0000111100110011", "0011001111110000", "0010001011101110", "0100010001110111",
)
P3 = (
    "0011001102212222", "0001001122112221", "0000200122112211", "0222002200110111", "0000000011221122", "0011001100220022",
    "0022002211111111", "0011001122112211", "0000000011112222", "0000111111112222", "0000111122222222", "0012001200120012",
    "0112011201120112", "0122012201220122", "0011011211221222", "0011200122002220", "0001001101121122", "0111001120012200",
    "0000112211221122", "0022002200221111", "0111011102220222", "0001000122212221", "0000001101220122", "0000110022102210",
    "0122012200110000", "0012001211222222", "0110122112210110", "0000011012211221", "0022110211020022", "0110011020022222",
    "0011012201220011", "0000200022112221", "0000000211221222", "0222002200120011", "0011001200220222", "0120012001200120",
    "0000111122220000", "0120120120120120", "0120201212010120", "0011220011220011", "0011112222000011", "0101010122222222",
    "0000000021212121", "0022112200221122", "0022001100220011", "0220122102201221", "0101222222220101", "0000212121212121",
    "0101010101012222", "0222011102220111", "0002111200021112", "0000211221122112", "0222011101110222", "0002111211120002",
    "0110011001102222", "0000000021122112", "0110011022222222", "0022001100110022", "0022112211220022", "0000000000002112",
    "0002000100020001", "0222122202221222", "0101222222222222", "0111201122012220",
)
ANCHOR2 = (15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15,
           15, 2, 8, 2, 2, 8, 8, 15, 2, 8, 2, 2, 8, 8, 2, 2,
           15, 15, 6, 8, 2, 8, 15, 15, 2, 8, 2, 2, 2, 15, 15, 6,
           6, 2, 6, 8, 15, 15, 2, 2, 15, 15, 15, 15, 15, 2, 2, 15)
ANCHOR3A = (3, 3, 15, 15, 8, 3, 15, 15, 8, 8, 6, 6, 6, 5, 3, 3,
            3, 3, 8, 15, 3, 3, 6, 10, 5, 8, 8, 6, 8, 5, 15, 15,
            8, 15, 3, 5, 6, 10, 8, 15, 15, 3, 15, 5, 15, 15, 15, 15,
            3, 15, 5, 5, 5, 8, 5, 10, 5, 10, 8, 13, 15, 12, 3, 3)
ANCHOR3B = (15, 8, 8, 3, 15, 15, 3, 8, 15, 15, 15, 15, 15, 15, 15, 8,
            15, 8, 15, 3, 15, 8, 15, 8, 3, 15, 6, 10, 15, 15, 10, 8,
            15, 3, 15, 10, 10, 8, 9, 10, 6, 15, 8, 15, 3, 6, 6, 8,
            15, 3, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 3, 15, 15, 8)


def _unq(v: int, n: int) -> int:
    v <<= 8 - n
    return v | (v >> n)


def bc7_block(b: bytes) -> list[tuple[int, int, int, int]]:
    """Sixteen RGBA pixels of one BC7 block."""
    bits = int.from_bytes(b, "little")
    if bits & 0xFF == 0:
        return [(0, 0, 0, 0)] * 16
    mode = (bits & -bits).bit_length() - 1
    if mode > 7:
        return [(0, 0, 0, 0)] * 16
    pos = mode + 1
    ns, pb, rb, isb, cb, ab, epb, spb, ib, ib2 = MODES[mode]

    def take(n):
        nonlocal pos
        v = (bits >> pos) & ((1 << n) - 1)
        pos += n
        return v

    part = take(pb)
    rot = take(rb)
    sel = take(isb)
    ne = ns * 2
    ep = [[take(cb) for _ in range(ne)] for _ in range(3)]
    if ab:
        ep.append([take(ab) for _ in range(ne)])
    nb = [cb, cb, cb, ab]
    if epb:
        pbits = [take(1) for _ in range(ne)]
    elif spb:
        shared = [take(1) for _ in range(ns)]
        pbits = [shared[e // 2] for e in range(ne)]
    else:
        pbits = None
    endpoints = []
    for e in range(ne):
        px = []
        for c in range(4):
            if c == 3 and not ab:
                px.append(255)
                continue
            v, n = ep[c][e], nb[c]
            if pbits:
                v, n = (v << 1) | pbits[e], n + 1
            px.append(_unq(v, n))
        endpoints.append(px)

    if ns == 1:
        subset, anchors = "0" * 16, (0,)
    elif ns == 2:
        subset, anchors = P2[part], (0, ANCHOR2[part])
    else:
        subset, anchors = P3[part], (0, ANCHOR3A[part], ANCHOR3B[part])
    idx = []
    for i in range(16):
        idx.append(take(ib - 1 if i in anchors else ib))
    idx2 = [take(ib2 - 1 if i == 0 else ib2) for i in range(16)] if ib2 else None

    w1, w2 = WEIGHTS[ib], WEIGHTS[ib2] if ib2 else None
    out = []
    for i in range(16):
        s = int(subset[i])
        e0, e1 = endpoints[2 * s], endpoints[2 * s + 1]
        if idx2 is None:
            w = w1[idx[i]]
            px = [((64 - w) * e0[c] + w * e1[c] + 32) >> 6 for c in range(4)]
        else:
            cw, aw = (w2[idx2[i]], w1[idx[i]]) if sel else (w1[idx[i]], w2[idx2[i]])
            px = [((64 - cw) * e0[c] + cw * e1[c] + 32) >> 6 for c in range(3)]
            px.append(((64 - aw) * e0[3] + aw * e1[3] + 32) >> 6)
        if rot:
            px[3], px[rot - 1] = px[rot - 1], px[3]
        out.append(tuple(px))
    return out


def decode(pack, name: str) -> tuple[int, int, bytearray]:
    """(width, height, RGBA bytes) of one entry's top mip level."""
    w, h, fmt = pack.info(name)
    if fmt != BC7:
        raise ValueError(f"{name}: format {fmt:#x} isn't supported")
    raw = image(pack, name)
    wb, hb = (w + 3) // 4, (h + 3) // 4
    stride = wb * 4 * 4
    rgba = bytearray(stride * hb * 4)
    for n, a in enumerate(addresses(pack, wb, hb)):
        bx, by = n % wb, n // wb
        pixels = bc7_block(raw[a:a + 16])
        for py in range(4):
            o = (by * 4 + py) * stride + bx * 16
            rgba[o:o + 16] = bytes(v for p in pixels[py * 4:py * 4 + 4] for v in p)
    if wb * 4 != w or hb * 4 != h:
        rgba = bytearray(b"".join(rgba[y * stride:y * stride + w * 4] for y in range(h)))
    return w, h, rgba


def halve(w: int, h: int, rgba: bytes) -> tuple[int, int, bytearray]:
    """Half size, averaging each 2x2 square (weighted by alpha so edges don't go dark)."""
    nw, nh = w // 2, h // 2
    out = bytearray(nw * nh * 4)
    s = w * 4
    for y in range(nh):
        r0, r1 = 2 * y * s, (2 * y + 1) * s
        for x in range(nw):
            o = 8 * x
            q = (rgba[r0 + o:r0 + o + 8], rgba[r1 + o:r1 + o + 8])
            a = (q[0][3], q[0][7], q[1][3], q[1][7])
            ta = sum(a)
            px = (y * nw + x) * 4
            if ta:
                for c in range(3):
                    out[px + c] = (q[0][c] * a[0] + q[0][4 + c] * a[1] + q[1][c] * a[2] + q[1][4 + c] * a[3] + ta // 2) // ta
            out[px + 3] = (ta + 2) // 4
    return nw, nh, out


def to_png(w: int, h: int, rgba: bytes) -> bytes:
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    s = w * 4
    raw = b"".join(b"\0" + bytes(rgba[y * s:(y + 1) * s]) for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def png(pack, name: str, size: int = 128) -> bytes:
    w, h, rgba = decode(pack, name)
    while size and w // 2 >= size:
        w, h, rgba = halve(w, h, rgba)
    return to_png(w, h, rgba)
