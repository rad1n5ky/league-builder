"""Fill the game's placeholder logos with the teams' own.

Three of the five team-logo packs have no art for High-A clubs: every High-A entry in LOGO1 (wide, 256x128),
LOGO4 (128 square: the daily calendar and other small spots) and LOGO5 (512 square) shows the same MLB or Minor
League Baseball mark. LOGO2 (256) and LOGO3 (512) do have each club's logo. Swaps and level moves carry the
placeholders to wherever a High-A club goes, including the majors.

run() finds every entry in LOGO1/4/5 that shows a placeholder (the same image shared by three or more teams) and
gives it the team's own logo from the same game's LOGO2/LOGO3: LOGO5 takes LOGO3's image as it is (same size and
format), LOGO4 takes LOGO2's halved, and LOGO1 takes that centred in its wide frame. Plain Python: the images are
re-encoded with a small BC7 (mode 6) encoder. Nothing is shipped; everything comes from the install's own files.
"""
from __future__ import annotations

import collections
import os

import re

from .builds import at
from .logos import LOGO_DIR, MLB_CODES, Pack
from .texdecode import BC7, addresses, block_addresses, decode, halve

W4 = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)


# ---------- BC7 mode 6: one subset, RGBA 7-bit endpoints + a p-bit each, 4-bit indices ----------
def _quant(v: tuple[int, ...]) -> tuple[tuple[int, ...], int]:
    """Best 7-bit + p-bit form of an 8-bit RGBA endpoint."""
    best = None
    for p in (0, 1):
        c = tuple(min(127, max(0, (x - p + 1) // 2)) for x in v)
        err = sum(((ci << 1 | p) - x) ** 2 for ci, x in zip(c, v))
        if best is None or err < best[0]:
            best = (err, c, p)
    return best[1], best[2]


def encode_block(px: list[tuple[int, int, int, int]]) -> bytes:
    """16 RGBA pixels (row-major) -> one BC7 mode 6 block."""
    if all(p[3] == 0 for p in px):
        return bytes(16)                                  # reserved mode: decodes to transparent black
    # endpoints: the two pixels furthest apart along the block's main colour direction (a few power iterations)
    mean = [sum(p[i] for p in px) / 16 for i in range(4)]
    d = [[p[i] - mean[i] for i in range(4)] for p in px]
    cov = [[sum(v[i] * v[j] for v in d) for j in range(4)] for i in range(4)]
    axis = [cov[i][i] for i in range(4)]
    axis[axis.index(max(axis))] += 1.0
    for _ in range(8):
        axis = [sum(cov[i][j] * axis[j] for j in range(4)) for i in range(4)]
        m = max(abs(a) for a in axis) or 1.0
        axis = [a / m for a in axis]
    proj = [sum(a * c for a, c in zip(axis, v)) for v in d]
    e0, e1 = px[proj.index(min(proj))], px[proj.index(max(proj))]
    (c0, p0), (c1, p1) = _quant(e0), _quant(e1)
    v0 = [c << 1 | p0 for c in c0]
    v1 = [c << 1 | p1 for c in c1]
    pal = [tuple(((64 - w) * a + w * b + 32) >> 6 for a, b in zip(v0, v1)) for w in W4]
    idx = [min(range(16), key=lambda k: sum((q - x) ** 2 for q, x in zip(pal[k], p))) for p in px]
    if idx[0] >= 8:                                       # the anchor index has no top bit: swap the endpoints
        c0, p0, c1, p1 = c1, p1, c0, p0
        idx = [15 - i for i in idx]
    bits, n = 1 << 6, 7                                   # mode 6
    for ch in range(4):
        for c in (c0, c1):
            bits |= c[ch] << n
            n += 7
    bits |= p0 << n | p1 << (n + 1)
    n += 2
    for k, i in enumerate(idx):
        w = 3 if k == 0 else 4
        bits |= i << n
        n += w
    return bits.to_bytes(16, "little")


def encode(w: int, h: int, rgba: bytes, pack: Pack | None = None) -> bytes:
    """An RGBA image -> one BC7 level, in the block order of `pack`'s version (Switch without one)."""
    wb, hb = (w + 3) // 4, (h + 3) // 4
    from .texwrite import _level_bytes
    ps5 = pack is not None and pack.ps5
    out = bytearray(((wb + 3) // 4) * ((hb + 3) // 4) * 256 if ps5 else _level_bytes(w, h, 16))
    for n, a in enumerate(addresses(pack, wb, hb) if ps5 else block_addresses(wb, hb)):
        bx, by = n % wb, n // wb
        px = []
        for y in range(4):
            o = ((by * 4 + y) * w + bx * 4) * 4
            px += [tuple(rgba[o + 4 * x:o + 4 * x + 4]) for x in range(4)]
        out[a:a + 16] = encode_block(px)
    return bytes(out)


def _put(pack: Pack, name: str, w: int, h: int, rgba: bytes) -> None:
    from .texwrite import _write_levels
    _write_levels(pack, name, [encode(w, h, rgba, pack)], b"")


def _centre(sw: int, sh: int, src: bytes, w: int, h: int) -> bytes:
    """src (sw x sh) centred in a transparent w x h frame."""
    out = bytearray(w * h * 4)
    x0, y0 = (w - sw) // 2, (h - sh) // 2
    for y in range(sh):
        o = ((y0 + y) * w + x0) * 4
        out[o:o + sw * 4] = src[y * sw * 4:(y + 1) * sw * 4]
    return bytes(out)


# ---------- the fill ----------
def _placeholders(pack: Pack, prefix: str) -> list[str]:
    """Team entries showing an image three or more teams share (main logos only: not City Connect, normal maps or
    the generic MLB marks)."""
    def team(n):                                          # logo4_sea, logo4aaa_tac, logo4a_eug (not logo4_navy etc.)
        m = re.fullmatch(re.escape(prefix) + r"(aaa|aa|a)?_([a-z0-9]+)", n)
        return bool(m) and (m.group(1) is not None or m.group(2) in MLB_CODES)
    names = [n for n in pack.entries if team(n)]
    by = collections.defaultdict(list)
    for n in names:
        by[pack.data(n)].append(n)
    return sorted(n for ns in by.values() if len(ns) >= 3 for n in ns)


def run(romfs: str) -> int:
    """Give every placeholder in LOGO1/4/5 its team's own logo. Returns how many entries changed."""
    folder = at(romfs, *LOGO_DIR)
    path = lambda k: os.path.join(folder, f"LOGO{k}.TEX")
    if not all(os.path.exists(path(k)) for k in (1, 2, 3, 4, 5)):
        return 0
    targets = {k: Pack(path(k)) for k in (1, 4, 5)}
    todo = {k: _placeholders(p, f"logo{k}") for k, p in targets.items()}
    if not any(todo.values()):
        return 0
    l2, l3 = Pack(path(2)), Pack(path(3))
    small: dict[str, tuple[int, int, bytes]] = {}

    def half_of(suffix: str):                              # the team's LOGO2 logo at 128
        if suffix not in small:
            w, h, px = decode(l2, "logo2" + suffix)
            small[suffix] = halve(w, h, px)
        return small[suffix]

    changed, dirty = 0, set()
    for k, names in todo.items():
        p = targets[k]
        for n in names:
            suffix = n[len(f"logo{k}"):]
            try:
                if k == 5:
                    if l3.info("logo3" + suffix) == p.info(n) and l3.raw_size("logo3" + suffix) == p.raw_size(n):
                        p.import_image(l3, "logo3" + suffix, n)
                    else:
                        continue
                else:
                    if "logo2" + suffix not in l2.entries or l2.info("logo2" + suffix)[2] != BC7:
                        continue
                    sw, sh, px = half_of(suffix)
                    w, h, fmt = p.info(n)
                    if fmt != BC7:
                        continue
                    if (w, h) == (sw, sh):
                        _put(p, n, w, h, px)
                    elif w >= sw and h >= sh:
                        _put(p, n, w, h, _centre(sw, sh, px, w, h))
                    else:
                        continue
                changed += 1
                dirty.add(k)
            except (KeyError, ValueError):
                continue
    if dirty:
        from . import gamefiles
        gamefiles.backup(romfs, [(*LOGO_DIR, f"LOGO{k}.TEX") for k in sorted(dirty)])   # keeps a stock copy first
        for k in dirty:
            targets[k].save()
    return changed
