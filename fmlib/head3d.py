"""The game's create-a-player head, for a 3D preview of a coach's or created player's looks.

AND/CREATEPLAYER/CREATEPLAYERHEAD_2017.MOD (+ .0.MOD) is read with Fastball Mod Manager's model reader (fmm_models,
MIT). Its meshes: head01 (two parts), allTeeth, allEyeLashes, eyes, insideMouth. The face sliders and the preset
faces are 335 named blendshapes, stored per mesh as a bit-packed stream (the layout's "Blendshapes" buffer; worked
out for League Builder):

- Mesh record in VOIDDRBL: +0x10 u16 = blendshape count + 1; +0x18 u32 = offset (from the record) of the component
  table; +0x60 u16 list = the blendshape number (into STRG BSHP) of each of the mesh's blendshapes.
- The mesh's Blendshapes stream record (from its stream block): +8 on, one 20-byte entry per blendshape: u16 6, u16 bits per vertex,
  u32 X, u32 0, u32 end (absolute byte offset in the Blendshapes buffer; an entry starts where the last ended, the
  first at the stream's first byte), u32 (unused here); 12 bytes after the entries, 48 bytes per blendshape: six
  (vertex count, bit length) pairs, one per level of detail, full detail first.
- Component table: 16-byte records (f32 scale, i32 bias, u16 width, u16 bit offset, f32 0); entry X uses records
  X..X+4 = x, y, z delta, vertex index, occlusion. Each moved vertex is one little-endian bit field of `bits` bits;
  component = (field >> offset & (2^width - 1)) + bias, times scale for the deltas; the index is the mesh's vertex.

The eyes have no blendshapes (the game moves them with joints); the preview moves each eye with the head vertices
around it. How the save's face sliders drive these shapes is League Builder's best reading of their names
(SLIDERS below), so the preview is close to the game, not exact. Hair, beards and skin colour aren't drawn.
"""
from __future__ import annotations

import base64
import json
import os
import re
import struct

from .fmm_models import iff, modl

REL = ("AND", "CREATEPLAYER", "CREATEPLAYERHEAD_2017")
PRESET = re.compile(r"(Black|Latin|Asian|White|Female)\d*$")

# APPEAR_VALUES index -> blendshape(s). A slider's weight is (value - its default) / 50 × GAIN (1 unless listed):
# measured against the game's Create a Player (Dec 21: ear protrusion 0 → 100 widens the head at the ears by about
# 23% in the game and 22% here; Head Size changes the face in the game by only a few percent): the game's preset face
# (HEAD_SHAPE) already gives the look, and the creator's default slider values (DEFAULT, the median of four players
# made in the game's Create a Player) leave it unchanged. Two names: the first below the default, the second above.
SLIDERS = {
    34: ("GlobalScale",), 35: ("HeadScaleX",), 36: ("HeadScaleY",), 37: ("HeadConeLow",), 38: ("HeadConeHi",),
    39: ("HeadTopHeight",), 40: ("ForeheadHeight", "ForeheadHeightUp"), 41: ("ForeheadDepth", "ForeheadDepthOut"),
    42: ("HairlineHeight",), 43: ("HairlineDepth",), 44: ("HeadTempleIndent",), 45: ("HeadBackHeight",),
    46: ("HeadBackDepth",), 47: ("HeadBackLowHeight",), 48: ("HeadBackLowDepth",), 49: ("FaceFeaturesHeight",),
    50: ("CheekBonesDefined",), 51: ("CheekBonesHeight",), 52: ("CheeksFat",), 53: ("CheekForward",),
    54: ("CheekBoneIn", "CheekBoneOut"), 56: ("EyeRegionDepth",), 57: ("EyeRegionHeight",), 58: ("EyesTransX",),
    59: ("EyesTransY",), 60: ("EyesTransZ",), 61: ("Deeper_Fold",), 62: ("EyelidBottomWidth",),
    63: ("EyelidBottomHeight",), 64: ("EyeSquinty",), 65: ("EyesRotate",), 66: ("BrowAngryShape",), 67: ("BrowDown",),
    68: ("BrowMiddleWidth",), 69: ("BrowMiddleHeight", "BrowMiddleHeightUp"), 70: ("BrowBoneWidth",),
    71: ("BrowWidth",), 72: ("BrowHeight",), 73: ("BrowDepth",), 74: ("BrowDepthZ",), 75: ("BrowThickness",),
    76: ("BrowFlesh",), 77: ("NoseRegionDepth",), 78: ("NoseRegionHeight",), 79: ("NoseTipUp",), 80: ("NoseRotateZ",),
    81: ("NoseDepth",), 82: ("NoseBallScale",), 83: ("NoseBottomHeight",), 84: ("NoseBottomWidth",),
    85: ("NoseMiddleWidth",), 86: ("NoseTopWidth",), 87: ("NoseBumpHeight",), 88: ("NoseBumpDepth",),
    89: ("NoseHeight",), 90: ("NoseBridgeWidth",), 91: ("NoseBridgeDepthOut",), 92: ("NoseBridgeDepthIn",),
    93: ("NostrilsFlare",), 94: ("NostrilsSpacing",), 95: ("NostrilHeight",), 96: ("NostrilWidth",),
    97: ("NostrilDepth",), 98: ("NostrilDepthUp",), 99: ("EarGlobalScale",), 100: ("EarScaleY",), 101: ("EarScaleX",),
    102: ("EarDumbo",), 103: ("EarScaleZ",), 104: ("EarRotateForward",), 105: ("EarHeight",), 106: ("EarsDepth",),
    107: ("EarBottomHeight",), 108: ("EarLobes",), 109: ("EarTopHeight",), 110: ("EarMidHeight",),
    111: ("EarBottomDepth",), 112: ("EarBottomWidth",), 113: ("EarMidDepth",), 114: ("EarMidWidth",),
    115: ("EarTopDepth",), 116: ("EarTopWidth",), 117: ("JawBig",), 118: ("JawAngle",), 119: ("JawProtrude",),
    120: ("JawSquare",), 121: ("JawCornerHeight",), 122: ("JawCornerWidth",), 123: ("LipsGlobalScale",),
    124: ("MuzzleDepth",), 125: ("MouthWidth",), 126: ("MouthDepth",), 127: ("MouthCorners",),
    128: ("MouthRegionHeight",), 129: ("MouthRegionDepth",), 130: ("MouthHeight",), 131: ("MouthCornersDepth",),
    132: ("MouthCornersWidth",), 133: ("LipTopHeight",), 134: ("LipTopDepth",), 135: ("LipBottomHeight",),
    136: ("LipBottomDepth",), 137: ("LipBottomWidth",), 138: ("LipBelowHeight",), 139: ("LipBelowDepth",),
    140: ("LipAboveHeight",), 141: ("LipAboveDepth",), 142: ("ChinBallWidth",), 143: ("ChinBallHeight", "ChinBallHeightUp"),
    144: ("ChinFullWidth",), 145: ("ChinFullHeight",), 146: ("ChinBallDepth",), 147: ("ChinFullDepth",),
    148: ("NeckWidth",), 149: ("NeckDepth",), 150: ("NeckAdamsAppleDepth",), 151: ("NeckAdamsAppleHeight",),
    152: ("NeckThroatChin",), 153: ("HeadScaleEarsX",), 154: ("HeadTemples",), 155: ("FaceRegionScaleXYZ",),
    156: ("FaceRegionDepth",), 157: ("FaceSkinny",), 158: ("FaceFat",), 159: ("Assymmetry1",), 160: ("Assymmetry2",),
    161: ("BrowInnerDrop",), 162: ("BrowOuterDrop",), 163: ("JawRotate",), 164: ("NeckThroatChinOut",),
    165: ("NoseBridgeHeight",), 166: ("LipTopWidth",), 167: ("EyeRegionWidth",), 168: ("BrowLift",),
    169: ("Eyelid_Hang",), 170: ("eyeClose",), 171: ("LidSquint",),
}
GAIN = {34: 0.1}
# the Create a Player defaults
DEFAULT = {34: 34, 35: 50, 36: 48, 37: 31, 38: 63, 39: 48, 40: 34, 41: 0, 42: 9, 43: 34, 44: 11, 45: 50, 46: 50, 47: 51, 48: 40, 49: 32, 50: 52, 51: 40, 52: 0, 53: 40, 54: 48, 56: 22, 57: 50, 58: 25, 59: 50, 60: 40, 61: 50, 62: 50, 63: 50, 64: 33, 65: 44, 66: 50, 67: 49, 68: 48, 69: 64, 70: 38, 71: 32, 72: 48, 73: 20, 74: 54, 75: 50, 76: 48, 77: 27, 78: 46, 79: 34, 80: 50, 81: 49, 82: 30, 83: 48, 84: 40, 85: 50, 86: 43, 87: 46, 88: 54, 89: 25, 90: 39, 91: 36, 92: 58, 93: 35, 94: 36, 95: 46, 96: 34, 97: 48, 98: 33, 99: 48, 100: 32, 101: 38, 102: 28, 103: 30, 104: 29, 105: 48, 106: 50, 107: 34, 108: 32, 109: 48, 110: 50, 111: 48, 112: 39, 113: 54, 114: 50, 115: 52, 116: 34, 117: 28, 118: 20, 119: 28, 120: 26, 121: 76, 122: 44, 123: 48, 124: 33, 125: 48, 126: 40, 127: 48, 128: 50, 129: 34, 130: 32, 131: 48, 132: 48, 133: 49, 134: 32, 135: 50, 136: 33, 137: 32, 138: 41, 139: 50, 140: 50, 141: 43, 142: 30, 143: 44, 144: 29, 145: 29, 146: 0, 147: 20, 148: 80, 149: 99, 150: 99, 151: 100, 152: 50, 153: 40, 154: 25, 155: 60, 156: 50, 157: 14, 158: 49, 159: 52, 160: 50, 161: 50, 162: 51, 163: 50, 164: 50, 165: 46, 166: 50, 167: 50, 168: 50, 169: 50, 170: 50, 171: 50}


def _find(romfs: str, parts: tuple) -> str | None:
    """Case-insensitive path under romfs."""
    cur = romfs
    for p in parts:
        try:
            hit = next((e for e in os.listdir(cur) if e.upper() == p.upper()), None)
        except OSError:
            return None
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur


def files(romfs: str) -> tuple[str, str] | None:
    folder = _find(romfs, REL[:-1])
    if not folder:
        return None
    desc = _find(folder, (REL[-1] + ".MOD",))
    geo = _find(folder, (REL[-1] + ".0.MOD",))
    return (desc, geo) if desc and geo else None


def _names(desc: bytes) -> list[str]:
    ch = next(c for c in iff.read(desc) if c.tag == b"STRGBSHP")
    count = struct.unpack_from("<I", ch.data, 0)[0]
    raw = ch.data[0x10 + 8 * count:]
    out = [s.decode("latin-1") for s in raw.split(b"\0") if s][:count]
    if len(out) != count:          # layout differs: fall back to every name-like string
        out = [s.decode() for s in re.findall(rb"[A-Za-z][A-Za-z0-9_]{2,}", ch.data)][:count]
    return out


def _shapes(m: modl.Model, mi: int, nbuf: int) -> list[tuple[int, list, list]]:
    """[(blendshape number, [vertex], [(dx, dy, dz)])] of mesh mi."""
    d, bs = m._drbl, m.vdata[nbuf]
    me = m.meshes[mi]
    rec = me.record
    count = struct.unpack_from("<H", d, rec + 0x10)[0] - 1
    if count <= 0:
        return []
    table = rec + struct.unpack_from("<I", d, rec + 0x18)[0]
    which = struct.unpack_from("<%dH" % count, d, rec + 0x60)
    s = me.streams[nbuf]
    o, prev, out = s.record + 8, s.first, []
    lods = s.record + 8 + 20 * count + 12          # per entry, 6 x (vertex count, its bit length): full detail first
    for k in range(count):
        six, bits, x, zero, end, _ = struct.unpack_from("<HHIIII", d, o)
        o += 20
        if six != 6 or zero != 0 or end < prev:
            raise ValueError(f"blendshape entry {k} of {me.name} isn't laid out as expected")
        comps = [struct.unpack_from("<fiHH", d, table + 16 * (x + c)) for c in range(4)]
        moved = struct.unpack_from("<I", d, lods + 48 * k)[0]
        if bits == 0 or moved == 0:
            out.append((which[k], [], []))
            prev = end
            continue
        if moved * bits > (end - prev) * 8:
            raise ValueError(f"blendshape entry {k} of {me.name} is shorter than its vertex count")
        n = int.from_bytes(bs[prev:end], "little")
        mask = (1 << bits) - 1
        verts, deltas = [], []
        for r in range(moved):
            v = (n >> (bits * r)) & mask
            vals = [((v >> off) & ((1 << w) - 1)) + bias for _, bias, w, off in comps]
            verts.append(vals[3])
            deltas.append((vals[0] * comps[0][0], vals[1] * comps[1][0], vals[2] * comps[2][0]))
        out.append((which[k], verts, deltas))
        prev = end
    return out


def _entry(mesh: int, verts: list, deltas: list) -> dict:
    """One mesh's part of a blendshape: vertex numbers (u16) and deltas (i16 × scale), base64."""
    top = max((abs(c) for t in deltas for c in t), default=0.0) or 1.0
    scale = top / 32767
    q = [max(-32767, min(32767, round(c / scale))) for t in deltas for c in t]
    return {"mesh": mesh, "idx": _b64("H", verts), "d": _b64("h", q), "scale": scale, "_v": verts, "_d": deltas}


def _b64(fmt: str, values) -> str:
    return base64.b64encode(struct.pack("<%d%s" % (len(values), fmt), *values)).decode()


def build(romfs: str) -> dict:
    found = files(romfs)
    if not found:
        raise FileNotFoundError("The game's create-a-player head (AND/CREATEPLAYER/CREATEPLAYERHEAD_2017.MOD) isn't in the game folder.")
    with open(found[0], "rb") as f:
        desc = f.read()
    with open(found[1], "rb") as f:
        geo = f.read()
    m = modl.Model(desc, geo)
    names = _names(desc)
    bufs = m.layouts[0].buffers
    nbuf = next(i for i, b in enumerate(bufs) if b.name == "Blendshapes")
    meshes, shapes = [], {}
    pos_of = {}
    for i, me in enumerate(m.meshes):
        dd = m.decode(i)
        pos = [c for p in dd["positions"] for c in p]
        tri = [c for t in dd["triangles"] for c in t]
        pos_of[i] = dd["positions"]
        meshes.append({"name": me.name, "pos": _b64("f", pos), "tri": _b64("H", tri), "count": len(dd["positions"])})
        for num, verts, deltas in _shapes(m, i, nbuf):
            if not verts:
                continue
            shapes.setdefault(names[num], []).append(_entry(i, verts, deltas))
    # eyes follow the head vertices around each eye
    eyes = next((i for i, me in enumerate(m.meshes) if me.name == "eyes"), None)
    head = 0
    if eyes is not None:
        hp = pos_of[head]
        sides = {}
        for side in (-1, 1):
            pts = [p for p in pos_of[eyes] if p[0] * side > 0]
            if not pts:
                continue
            c = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            near = sorted(range(len(hp)), key=lambda j: sum((hp[j][k] - c[k]) ** 2 for k in range(3)))[:40]
            sides[side] = (set(near), [j for j, p in enumerate(pos_of[eyes]) if p[0] * side > 0])
        for nm, lst in shapes.items():
            for e in lst:
                if e["mesh"] != head:
                    continue
                at = dict(zip(e["_v"], e["_d"]))
                verts, deltas = [], []
                for side, (near, evs) in sides.items():
                    moved = [at[j] for j in near if j in at]
                    if not moved:
                        continue
                    avg = [sum(t[k] for t in moved) / len(near) for k in range(3)]
                    for v in evs:
                        verts.append(v)
                        deltas.extend(avg)
                if verts:
                    lst.append(_entry(eyes, verts, [tuple(deltas[3 * k:3 * k + 3]) for k in range(len(verts))]))
                break
    for lst in shapes.values():
        for e in lst:
            e.pop("_v", None)
            e.pop("_d", None)
    presets = [n for n in names if PRESET.match(n)]
    return {"meshes": meshes, "shapes": shapes, "presets": presets,
            "sliders": {str(k): list(v) for k, v in SLIDERS.items()}, "default": {str(k): v for k, v in DEFAULT.items()},
            "gain": {str(k): v for k, v in GAIN.items()}}


def cached(romfs: str, cache_dir: str, ps5: bool = False) -> str:
    """The head as JSON text, built once per game install and kept in cache_dir. The PS5 version's model
    (PS4/CREATEPLAYER) stores its face shapes another way, so it gets the head last read from a Switch install."""
    found = files(romfs)
    if not found and ps5:
        old = sorted(f for f in (os.listdir(cache_dir) if os.path.isdir(cache_dir) else []) if f.startswith("head3d-") and f.endswith("-v4.json"))
        if not old:
            raise FileNotFoundError("The 3D preview isn't available for the PS5 version yet. If you also have the Switch version, "
                                    "open Edit looks once with it and the preview works here too.")
        with open(os.path.join(cache_dir, old[-1]), encoding="utf-8") as f:
            return f.read()
    if not found:
        raise FileNotFoundError("The game's create-a-player head isn't in the game folder.")
    st = os.stat(found[1])
    key = f"head3d-{st.st_size}-{int(st.st_mtime)}-v4.json"
    path = os.path.join(cache_dir, key)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    text = json.dumps(build(romfs))
    os.makedirs(cache_dir, exist_ok=True)
    for old in os.listdir(cache_dir):
        if old.startswith("head3d-"):
            try:
                os.remove(os.path.join(cache_dir, old))
            except OSError:
                pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return text
