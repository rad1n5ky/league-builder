"""Finished uniform art shipped with League Builder, as patches to the game's own texture packs.

A patch (.unipatch) holds, for each changed entry of one .TEX pack, the entry's description (0x60-0x13F: size,
format, mip chunk table) and its image data (every chunk, as the game stores it). Applying it appends the data to
the pack and points the entry at it, so nothing needs decoding or encoding at install time (no extra packages).
Patches are made from a finished pack and the pack it started from (tools/make_unipatch.py).

File: b"UNIPATCH1", u32 count, then per entry: u16 name length, name (ascii), 0xE0 description bytes,
u32 data length, data.
"""
from __future__ import annotations

import struct

from .logos import DESC, Pack

MAGIC = b"UNIPATCH1"
DESC_LEN = DESC.stop - DESC.start
CHUNK_FIELDS = ((0xD4, None), (0xE8, 0xEC), (0xFC, 0x100), (0x110, 0x114))     # (compressed size, offset)


def _span(pack: Pack, name: str) -> tuple[int, int]:
    """(absolute offset, length) of all of an entry's image data."""
    o = pack.entries[name.lower()]
    base = struct.unpack_from("<I", pack.d, o + 0x134)[0]
    end = 0
    for c_off, rel_off in CHUNK_FIELDS:
        comp = struct.unpack_from("<I", pack.d, o + c_off)[0]
        rel = 0 if rel_off is None else struct.unpack_from("<I", pack.d, o + rel_off)[0]
        if comp:
            end = max(end, rel + comp)
    return base, end


def make(finished: Pack, start: Pack) -> bytes:
    """A patch turning `start` into `finished` (entries whose image differs)."""
    out = [MAGIC, b""]
    n = 0
    for name, o in finished.entries.items():
        a_off, a_len = _span(finished, name)
        data = bytes(finished.d[a_off:a_off + a_len])
        if name in start.entries:
            b_off, b_len = _span(start, name)
            so = start.entries[name]
            same_desc = finished.d[o + DESC.start:o + 0x134] == start.d[so + DESC.start:so + 0x134]
            if same_desc and bytes(start.d[b_off:b_off + b_len]) == data:
                continue
        nb = name.encode("ascii")
        out.append(struct.pack("<H", len(nb)) + nb + bytes(finished.d[o + DESC.start:o + DESC.stop])
                   + struct.pack("<I", len(data)) + data)
        n += 1
    out[1] = struct.pack("<I", n)
    return b"".join(out)


def apply(pack: Pack, patch: bytes) -> int:
    """Apply a patch to a pack in memory. Returns the entries changed."""
    if patch[:len(MAGIC)] != MAGIC:
        raise ValueError("not a uniform patch")
    pos = len(MAGIC)
    (n,) = struct.unpack_from("<I", patch, pos); pos += 4
    first = min(struct.unpack_from("<I", pack.d, e + 0x134)[0] for e in pack.entries.values())
    done = 0
    for _ in range(n):
        (ln,) = struct.unpack_from("<H", patch, pos); pos += 2
        name = patch[pos:pos + ln].decode("ascii"); pos += ln
        desc = patch[pos:pos + DESC_LEN]; pos += DESC_LEN
        (dl,) = struct.unpack_from("<I", patch, pos); pos += 4
        data = patch[pos:pos + dl]; pos += dl
        if name not in pack.entries:
            continue
        pack.d.extend(b"\0" * (-len(pack.d) % 16))
        off = len(pack.d)
        pack.d.extend(data)
        pack.d.extend(b"\0" * (-len(pack.d) % 16))
        o = pack.entries[name]
        pack.d[o + DESC.start:o + DESC.stop] = desc
        struct.pack_into("<I", pack.d, o + 0x134, off)
        done += 1
    struct.pack_into("<I", pack.d, 0x0C, len(pack.d) - first)
    return done
