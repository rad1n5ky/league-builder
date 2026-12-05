"""Team logos in the game's texture packs NSW/UI/ART/TEXTURES/LOGO1.TEX ... LOGO5.TEX (TX12NSW format).

Each pack holds one entry per team and logo kind, named <prefix>_<team code>: logo1_stl, logo1_stl_cc (City
Connect), logo1aaa_nas (a Triple-A club), logo1ngl_..., logo1wbc_..., logo1uni_... (colleges) and so on.

An entry is 0x140 bytes: hash and name (0x00-0x5F), then the description of the image (size, format, mip
chunks) and the absolute offset of its compressed data (0x60-0x13F). Giving one team another team's logo is a
matter of copying that description, so both entries point at the same image data. Nothing is decoded or
re-encoded, and the pack keeps its size. Only done when both images have the same size and format.
"""
from __future__ import annotations

import os
import re
import struct

ENTRY = 0x140
DESC = slice(0x60, ENTRY)       # the part of an entry that describes and locates the image
PACKS = [f"LOGO{n}.TEX" for n in range(1, 6)] + ["LOGONORMALMAP3.TEX", "LOGONORMALMAP5.TEX"]
# Ballpark pictures and logos (stadium select, loading screens), named after the park code, which for MLB parks is
# the team code. They belong to the park, so they never move with a team.
PARK_PACKS = ("STADIUMLOGOS.TEX", "STADIUMSELECT.TEX")
LOGO_DIR = ("NSW", "UI", "ART", "TEXTURES")


class Pack:
    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            self.d = bytearray(f.read())
        if self.d[:7] != b"TX12NSW":
            raise ValueError(f"{path}: not a TX12NSW texture pack")
        self.entries: dict[str, int] = {}           # lower-case name -> entry position
        o, first = 0x20, len(self.d)
        while o + ENTRY <= first:
            name = bytes(self.d[o + 0x10:o + 0x50]).split(b"\0")[0].decode("ascii", "replace")
            off = struct.unpack_from("<I", self.d, o + 0x134)[0]
            if not name or off < o + ENTRY or off >= len(self.d):
                break
            first = min(first, off)
            self.entries[name.lower()] = o
            o += ENTRY

    def info(self, name: str) -> tuple[int, int, int]:
        o = self.entries[name.lower()]
        w, h = struct.unpack_from("<HH", self.d, o + 0x64)
        fmt = struct.unpack_from("<H", self.d, o + 0x13C)[0]
        return w, h, fmt

    def copy_image(self, src: str, dst: str) -> None:
        """Make entry dst show entry src's image."""
        if self.info(src) != self.info(dst):
            raise ValueError(f"{src} {self.info(src)} and {dst} {self.info(dst)} differ in size or format")
        s, t = self.entries[src.lower()], self.entries[dst.lower()]
        self.d[t + DESC.start:t + DESC.stop] = self.d[s + DESC.start:s + DESC.stop]

    def data(self, name: str) -> bytes:
        """The compressed image data of an entry."""
        o = self.entries[name.lower()]
        off, size = struct.unpack_from("<I", self.d, o + 0x134)[0], struct.unpack_from("<I", self.d, o + 0xD4)[0]
        return bytes(self.d[off:off + size])

    def raw_size(self, name: str) -> int:
        return struct.unpack_from("<I", self.d, self.entries[name.lower()] + 0xD0)[0]

    def import_image(self, src: "Pack", src_name: str, dst: str) -> bool:
        """Make entry dst show an image from another pack: its data is appended to this pack and dst's
        description is pointed at it. Needs the same size and format. False if dst already shows it."""
        if src.info(src_name) != self.info(dst) or src.raw_size(src_name) != self.raw_size(dst):
            raise ValueError(f"{src_name} {src.info(src_name)} and {dst} {self.info(dst)} differ in size or format")
        data = src.data(src_name)
        if self.data(dst) == data:
            return False
        first = min(struct.unpack_from("<I", self.d, o + 0x134)[0] for o in self.entries.values())
        self.d.extend(b"\0" * (-len(self.d) % 16))
        new_off = len(self.d)
        self.d.extend(data)
        self.d.extend(b"\0" * (-len(self.d) % 16))
        t = self.entries[dst.lower()]
        s_ = src.entries[src_name.lower()]
        self.d[t + DESC.start:t + DESC.stop] = src.d[s_ + DESC.start:s_ + DESC.stop]
        struct.pack_into("<I", self.d, t + 0x134, new_off)
        struct.pack_into("<I", self.d, 0x0C, len(self.d) - first)       # size of the data area
        return True

    def save(self, path: str | None = None) -> None:
        with open(path or self.path, "wb") as f:
            f.write(self.d)


MLB_CODES = ["bal", "bos", "nyy", "tb", "tor", "cws", "cle", "det", "kc", "min", "hou", "laa", "ath", "sea", "tex",
             "atl", "mia", "nym", "phi", "was", "chc", "cin", "mil", "pit", "stl", "az", "col", "lad", "sd", "sf"]
# Other names some image files use for a team (the cap insignia files call the White Sox "chw").
ALIASES = {"cws": ("chw",)}


def code_names(code: str) -> tuple[str, ...]:
    return (code,) + ALIASES.get(code, ())


LEVELS = {"": "MLB", "aaa": "Triple-A", "aa": "Double-A", "a": "Single-A", "ngl": "Negro Leagues",
          "uni": "College", "wbc": "World Baseball Classic", "hs": "High school", "ms": "Other"}


def split_key(key: str) -> tuple[str, str]:
    """'aaa_nas' -> ('aaa', 'nas'); 'stl' -> ('', 'stl'): a logo family and team code."""
    k = key.lower()
    if "_" in k and k.split("_", 1)[0] in LEVELS:
        return tuple(k.split("_", 1))
    return "", k


def logos_for(pack: Pack, code: str, prefix: str | None = None) -> list[str]:
    """Entry names of one team in this pack, e.g. ('stl', '') -> logo1_stl, logo1_stl_cc (and _n normal maps).
    prefix None matches any family (aaa, aa, wbc...)."""
    fam = r"[a-z]*" if prefix is None else re.escape(prefix)
    rx = re.compile(r"^logo\d" + fam + "_" + re.escape(code.lower()) + r"(_cc)?(_n)?$")
    return sorted(n for n in pack.entries if rx.match(n))


def resolve(pack: Pack, key: str) -> tuple[str, str]:
    """A source key to (family, code). A bare code must name exactly one team ('nas'); 'col' needs 'aaa_col'."""
    prefix, code = split_key(key)
    if "_" in key or prefix:
        return prefix, code
    fams = sorted({re.match(r"^logo\d([a-z]*)_", n).group(1) for n in logos_for(pack, code)})
    if not fams:
        raise ValueError(f"No logos for '{key}'.")
    if len(fams) > 1:
        raise ValueError(f"'{key}' is more than one team: " + ", ".join(f"{f}_{code}" if f else code for f in fams))
    return fams[0], code


def sources(pack: Pack) -> list[dict]:
    """Every team with a logo in this pack (LOGO1): [{key, family, level, code}]."""
    out = []
    for n in sorted(pack.entries):
        m = re.match(r"^logo\d([a-z]*)_([a-z0-9]+)$", n)
        if m and m.group(1) in LEVELS:
            fam, code = m.groups()
            out.append({"key": f"{fam}_{code}" if fam else code, "family": fam, "level": LEVELS[fam], "code": code})
    return out


def give_logos(packs: list[Pack], src: str, dst: str) -> list[tuple[str, str]]:
    """Every logo of team dst (normal and City Connect, and the 3D normal maps) shows team src's main logo of that
    kind. src and dst are keys like 'aaa_nas' or 'stl' (a bare dst is a major-league team).
    Returns the (source, destination) pairs changed."""
    sf, sc = resolve(packs[0], src)
    df, dc = split_key(dst)
    done = []
    for p in packs:
        mine = logos_for(p, sc, sf)
        for d in logos_for(p, dc, df):
            normal = d.endswith("_n")
            s_ = [n for n in mine if "_cc" not in n and n.endswith("_n") == normal]
            if s_:
                p.copy_image(s_[0], d)
                done.append((s_[0], d))
    return done


# Major-league-only team images (no minor-league versions exist): filled with the source team's logo.
# (pack, entry pattern for the team, logo pack to take it from)
IMPORTS = [
    ("PINS.TEX", "pin_{}", "LOGO2.TEX"),
    ("TEAMBRANDING_1.TEX", "pin_{}", "LOGO2.TEX"),
    ("TEAMBRANDING_5.TEX", "patch_{}", "LOGO3.TEX"),
    ("CHALKLOGOS.TEX", "chalk_{}", "LOGO3.TEX"),
    ("TEAMBRANDING_3.TEX", "cap_left_{}(_cc)?", "LOGO3.TEX"),     # the cap insignia (LOGO5 is the full roundel)
    ("TEAMBRANDING_4.TEX", "cap_right_{}(_cc)?", "LOGO3.TEX"),
]
# Left alone: network_*_<team> (TV network), stadium_<team> (the park), bg_stylized_ and skyline_ (the city).


def import_logos(folder: str, src: str, dst_code: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Fill the major-league-only images of dst_code with src's logo. Returns (changes, packs changed)."""
    done, changed, cache = [], [], {}

    def pack(name):
        if name not in cache:
            path = os.path.join(folder, name)
            cache[name] = Pack(path) if os.path.exists(path) else None
        return cache[name]
    for name, pattern, logo_pack in IMPORTS:
        p, lp = pack(name), pack(logo_pack)
        if p is None or lp is None:
            continue
        sf, sc = resolve(lp, src)
        src_ = [n for n in logos_for(lp, sc, sf) if "_cc" not in n and not n.endswith("_n")]
        if not src_:
            continue
        codes = "(?:" + "|".join(re.escape(c) for c in code_names(dst_code.lower())) + ")"
        rx = re.compile("^" + pattern.format(codes) + "$")
        for dst in sorted(n for n in p.entries if rx.match(n)):
            try:
                if p.import_image(lp, src_[0], dst):
                    done.append((f"{logo_pack}:{src_[0]}", f"{name}:{dst}"))
                    if name not in changed:
                        changed.append(name)
            except ValueError as e:
                done.append(("skipped", f"{name}:{dst} ({e})"))
    for name in changed:
        cache[name].save()
    return done, changed


def pack_paths_unused(romfs: str) -> list[str]:
    return [os.path.join(romfs, *LOGO_DIR, n) for n in PACKS]
