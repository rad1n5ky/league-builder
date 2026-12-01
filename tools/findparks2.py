"""Find the game's ordered ballpark table in the Switch program (game\\exefs\\main). Read-only.

Loads the NSO the way the console does (segments, LZ4, MOD0, dynamic relocations), finds every
pointer to a ballpark folder code, then prints any evenly spaced table of them in order.

Usage:  python findparks2.py "<your game folder>\\game\\exefs\\main"
Writes findparks2.txt next to this script.
"""
import os
import struct
import sys
from collections import defaultdict

PARKS = """AAP ARZ ATL AX_CENTRAL_SSC AX_COLLEGE_ARK AX_COLLEGE_CLEM AX_COLLEGE_CSUF AX_COLLEGE_FRES AX_COLLEGE_FSU
AX_COLLEGE_LSU AX_COLLEGE_MICH AX_COLLEGE_OP AX_COLLEGE_OSU AX_COLLEGE_SCAR AX_COLLEGE_STAN AX_COLLEGE_TCU
AX_COLLEGE_TENN AX_COLLEGE_UCLA AX_COLLEGE_UF AX_COLLEGE_UNC AX_COLLEGE_UTEX AX_COLLEGE_UVA AX_COLLEGE_VAN
AX_COLLEGE_WAKE AX_EAST_PGP AX_NORTH_RPF AX_WEST_BEF BAL BAR BAY BMS BOS BRS CAP CCF CHC CHW CIN CLE COL CRAS
CRAS2 CRAS3 CRAS4 CRAS5 CRAS6 CRAS7 CRAS8 CRAS9 CRAS10 CRAS11 CRAS12 CRAS13 CRAS14 CRAS15 CRAS16 CRAS17 CRAS18
CRAS19 CRAS20 CRAS21 CRAS22 CRAS23 CRAS24 CRAS25 CRAS26 CRAS27 CRAS28 CRAS29 CRAS30 CRO CRY CUSTOM DET DPF EHB
FLA FOD FOR FRA GRI GVS HIG HOU IND IRO JPS KC LAA LAD LMP MAJ MIL MIN MSF NGL_COM NGL_FOR NGL_HDP NGL_KC NGL_MAC
NGL_NEW NGL_PIT NGL_RWD NGL_SSD NGL_STL NGL_TRP NOWHERE NYM NYY OLD_ATL OLD_FLA OLD_MIN OLD_NYM OLD_NYY OLD_SEA
OLD_TEX OSP OZ PHI PIT POL POR RIV SAC SD SEA SF SHI SHP SPO ST1 STA STL TB TEX TOK TOR WAS WAT WBC_AUSTRALIA
WBC_BRAZIL WBC_CANADA WBC_COLOMBIA WBC_CUBA WBC_DOMINICANREPUBLIC WBC_GREATBRITAIN WBC_ISRAEL WBC_ITALY WBC_JAPAN
WBC_KOREA WBC_MEXICO WBC_NETHERLANDS WBC_NICARAGUA WBC_PANAMA WBC_PUERTORICO WBC_USA WBC_VENEZUELA WGN XCRAS
MILB_CLP MILB_DCJ MILB_HMF MILB_SMB MILB_SWP MINIS_CC MINIS_LL MINIS_LL_MAD MINIS_LW MINIS_PIN MINIS_SS MINIS_TK""".split()
PARKSET = set(PARKS)


def lz4_block(src, size):
    dst = bytearray()
    i = 0
    while i < len(src):
        tok = src[i]; i += 1
        n = tok >> 4
        if n == 15:
            while True:
                b = src[i]; i += 1; n += b
                if b != 255:
                    break
        dst += src[i:i + n]; i += n
        if i >= len(src):
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        m = tok & 15
        if m == 15:
            while True:
                b = src[i]; i += 1; m += b
                if b != 255:
                    break
        m += 4
        start = len(dst) - off
        if off >= m:
            dst += dst[start:start + m]
        else:
            for k in range(m):
                dst.append(dst[start + k])
    if len(dst) != size:
        raise ValueError(f"LZ4 size {len(dst)} != {size}")
    return bytes(dst)


def load_nso(data):
    if data[:4] != b"NSO0":
        raise ValueError("not an NSO file")
    flags = struct.unpack_from("<I", data, 0xC)[0]
    segs = []
    for k, (h, fs) in enumerate(((0x10, 0x60), (0x20, 0x64), (0x30, 0x68))):
        foff, moff, size = struct.unpack_from("<III", data, h)
        fsize = struct.unpack_from("<I", data, fs)[0]
        raw = data[foff:foff + fsize]
        seg = lz4_block(raw, size) if flags & (1 << k) else raw[:size]
        segs.append((moff, seg))
    bss = struct.unpack_from("<I", data, 0x3C)[0]
    end = max(m + len(s) for m, s in segs) + bss
    img = bytearray(end)
    for m, s in segs:
        img[m:m + len(s)] = s
    return img, segs


def relocations(img):
    mod0 = struct.unpack_from("<I", img, 4)[0]
    if img[mod0:mod0 + 4] != b"MOD0":
        raise ValueError("MOD0 not found")
    dyn = mod0 + struct.unpack_from("<i", img, mod0 + 4)[0]
    tags = {}
    p = dyn
    while True:
        tag, val = struct.unpack_from("<qQ", img, p)
        p += 16
        if tag == 0:
            break
        tags.setdefault(tag, val)
    refs = {}
    if 7 in tags:  # DT_RELA, DT_RELASZ
        base, size = tags[7], tags.get(8, 0)
        for q in range(base, base + size, 24):
            off, info, add = struct.unpack_from("<QQq", img, q)
            if info & 0xffffffff == 1027:  # R_AARCH64_RELATIVE
                refs[off] = add
    if 36 in tags:  # DT_RELR
        base, size = tags[36], tags.get(35, 0)
        where = 0
        for q in range(base, base + size, 8):
            e = struct.unpack_from("<Q", img, q)[0]
            if e & 1 == 0:
                where = e
                refs[where] = struct.unpack_from("<Q", img, where)[0]
                where += 8
            else:
                for b in range(63):
                    if e >> (b + 1) & 1:
                        a = where + b * 8
                        refs[a] = struct.unpack_from("<Q", img, a)[0]
                where += 63 * 8
    return refs


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    with open(sys.argv[1], "rb") as f:
        data = f.read()
    img, segs = load_nso(data)
    refs = relocations(img)
    # every NUL-terminated park code in the image -> address
    addr = {}
    for code in PARKS:
        key = code.encode()
        s = 0
        while True:
            i = img.find(key + b"\0", s)
            if i < 0:
                break
            if i == 0 or img[i - 1] == 0:
                addr[i] = code
            s = i + 1
    # slots that point at a park code (relocated pointers, plus raw 8-byte values as a fallback)
    hits = {slot: addr[t] for slot, t in refs.items() if t in addr}
    if len(hits) < 20:
        for slot in range(0, len(img) - 8, 8):
            v = struct.unpack_from("<Q", img, slot)[0]
            if v in addr:
                hits[slot] = addr[v]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "findparks2.txt")
    with open(out, "w", encoding="utf-8") as rep:
        rep.write(f"segments {[(hex(m), len(s)) for m, s in segs]}  relocs {len(refs)}  "
                  f"park strings {len(addr)}  pointers to them {len(hits)}\n\n")
        slots = sorted(hits)
        seen = set()
        for stride in (8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 96, 112, 128, 144, 160, 192, 256):
            for s0 in slots:
                if (s0, stride) in seen or s0 - stride in hits:
                    continue
                run, s = [], s0
                miss = 0
                while miss <= 2:
                    if s in hits:
                        run.append((s, hits[s])); miss = 0
                    else:
                        run.append((s, "?")); miss += 1
                    s += stride
                while run and run[-1][1] == "?":
                    run.pop()
                named = [c for _, c in run if c != "?"]
                if len(set(named)) >= 8 and len(named) >= 0.75 * len(run):
                    for a, _ in run:
                        seen.add((a, stride))
                    rep.write(f"--- table at 0x{s0:x}, stride {stride}, {len(run)} entries\n")
                    rep.write("\n".join(f"{i:4} {c}" for i, (_, c) in enumerate(run)) + "\n\n")
    print("Done. Send", out)


if __name__ == "__main__":
    main()
