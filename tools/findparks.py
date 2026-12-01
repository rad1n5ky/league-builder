"""Find the game's ballpark list inside the PC port's program files. Read-only.

Usage:  python findparks.py "<your game folder>"
Writes findparks.txt next to this script. Send that file back.
"""
import os
import re
import sys

KEYS = [b"OLD_SEA", b"OLD_NYY", b"NGL_RWD", b"WBC_JAPAN"]
EXTS = (".exe", ".dll", ".nso", ".bin", "")      # "" = files with no extension (e.g. an extracted 'main')
MAX = 600 * 1024 * 1024
STR = re.compile(rb"[A-Z0-9_]{2,24}")


def strings_around(data, at, span=6000):
    lo, hi = max(0, at - span), min(len(data), at + span)
    out = []
    for m in STR.finditer(data, lo, hi):
        s, e = m.start(), m.end()
        if (s == 0 or data[s - 1] == 0) and (e >= len(data) or data[e] == 0):   # NUL-terminated
            out.append((s, m.group().decode()))
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = sys.argv[1]
    report = os.path.join(os.path.dirname(os.path.abspath(__file__)), "findparks.txt")
    with open(report, "w", encoding="utf-8") as rep:
        for dp, dn, files in os.walk(root):
            if os.sep + "romfs" in dp.lower() or "romfs" in [p.lower() for p in dp.split(os.sep)]:
                continue
            for fn in files:
                if os.path.splitext(fn)[1].lower() not in EXTS:
                    continue
                p = os.path.join(dp, fn)
                try:
                    if not 1024 < os.path.getsize(p) < MAX:
                        continue
                    with open(p, "rb") as f:
                        data = f.read()
                except OSError:
                    continue
                hits = [(k, m.start()) for k in KEYS for m in re.finditer(re.escape(k) + rb"\0", data)]
                if not hits:
                    continue
                rep.write(f"=== {os.path.relpath(p, root)}  ({len(data)} bytes)\n")
                done = set()
                for k, at in hits:
                    if any(abs(at - d) < 6000 for d in done):
                        continue
                    done.add(at)
                    rep.write(f"--- around {k.decode()} at 0x{at:x}\n")
                    rep.write(" ".join(s for _, s in strings_around(data, at)) + "\n")
                rep.write("\n")
                print("found in", p)
    print("Done. Send", report)


if __name__ == "__main__":
    main()
