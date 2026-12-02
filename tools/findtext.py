"""Find where a word lives in the game's files. Read-only.

Searches every romfs file except large audio/video/texture/model files, plus the program itself
(exefs\\main, unpacked first), for the word as UTF-8/ASCII and as UTF-16. Prints each file and a bit of
the text around each hit.

Usage:  python tools/findtext.py "<your game folder>" Redbirds
        python tools/findtext.py "<your game folder>" hex:DF4601     (a colour or other bytes: RGB and BGR order,
                                                                     raw bytes and as text)
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from findparks2 import load_nso  # noqa: E402

SKIP = {".SKX", ".BK2", ".TEX", ".MOD", ".AT9", ".WEBP", ".FBN", ".CB"}
LIMIT = 64 * 1024 * 1024


def show_hex(name, data, hexstr):
    hits = 0
    raw = bytes.fromhex(hexstr)
    for needle, label in ((raw, "bytes"), (raw[::-1], "bytes reversed"), (hexstr.encode(), "text"),
                          (hexstr.lower().encode(), "text")):
        for m in re.finditer(re.escape(needle), data if label != "text" else data, re.I if label == "text" else 0):
            ctx = data[max(0, m.start() - 24):m.end() + 24]
            print(f"{name} @0x{m.start():X} ({label}): {ctx.hex(' ') if label != 'text' else ctx.decode('latin-1')}")
            hits += 1
            if hits >= 20:
                print(f"{name}: more hits not shown")
                return hits
    return hits


def show(name, data, word):
    if word.lower().startswith("hex:"):
        return show_hex(name, data, word[4:])
    hits = 0
    for enc in ("utf-8", "utf-16-le"):
        w = word.encode(enc)
        for m in re.finditer(re.escape(w), data, re.I if enc == "utf-8" else 0):
            ctx = data[max(0, m.start() - 60):m.end() + 60]
            text = ctx.decode(enc, "replace") if enc == "utf-8" else ctx.decode(enc, "replace")
            text = re.sub(r"[\x00-\x1f]+", " | ", text)
            print(f"{name} @0x{m.start():X} ({enc}): ...{text}...")
            hits += 1
            if hits >= 20:
                print(f"{name}: more hits not shown")
                return hits
    return hits


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    game, word = sys.argv[1], sys.argv[2]
    roots = [os.path.join(game, *p) for p in (("game", "romfs"), ("romfs",), ())]
    romfs = next((r for r in roots if os.path.isdir(os.path.join(r, "NSW"))), None)
    if not romfs:
        sys.exit(f"No romfs found under {game}")
    total = 0
    for dirpath, _, files in os.walk(romfs):
        for fn in files:
            path = os.path.join(dirpath, fn)
            if os.path.splitext(fn)[1].upper() in SKIP or os.path.getsize(path) > LIMIT:
                continue
            with open(path, "rb") as f:
                total += show(os.path.relpath(path, romfs), f.read(), word)
    main_path = os.path.join(os.path.dirname(romfs), "exefs", "main")
    if os.path.exists(main_path):
        print("Unpacking the program (a minute or two)...")
        with open(main_path, "rb") as f:
            img, _ = load_nso(f.read())
        total += show("exefs\\main", bytes(img), word)
    print(f"{total} hits.")


if __name__ == "__main__":
    main()
