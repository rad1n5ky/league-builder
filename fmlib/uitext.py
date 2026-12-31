"""Menu text in the game's language files (NSW/UI/**/*.LANG_EN and *.NSW_EN).

Each string is UTF-8 and ends with a zero byte; tables elsewhere in the file point at the strings, so a string
can be changed in place as long as the new text is no longer than the old (the rest is filled with zeros).
"""
from __future__ import annotations

import glob
import os
import re

from .builds import at, is_ps5


def lang_files(romfs: str) -> list[str]:
    """Layout text (*.LANG_EN) and display text (DISPLAYTEXT/*.NSW_EN, e.g. the "Go, Redbirds!" rally names).
    Both find each string through an offset table, so shortening a string in place is safe."""
    ui = at(romfs, "NSW", "UI")
    return sorted(glob.glob(os.path.join(ui, "**", "*.LANG_EN"), recursive=True)
                  + glob.glob(os.path.join(ui, "**", "*.PS5_EN" if is_ps5(romfs) else "*.NSW_EN"), recursive=True))


def strings_with(data: bytes, word: str) -> list[tuple[int, str]]:
    """(offset, text) of every zero-ended string containing word (case-insensitive)."""
    out, w = [], word.lower().encode("utf-8")
    for m in re.finditer(re.escape(w), data.lower()):
        start = data.rfind(b"\0", 0, m.start()) + 1
        end = data.index(b"\0", m.end())
        if out and out[-1][0] == start:
            continue
        out.append((start, data[start:end].decode("utf-8", "replace")))
    return out


def replace(data: bytearray, old: str, new: str) -> list[tuple[str, str]]:
    """Replace old with new inside every string that contains it. Skips strings the new text would outgrow."""
    done = []
    for start, text in strings_with(bytes(data), old):
        changed = re.sub(re.escape(old), new, text, flags=re.I)
        raw_old, raw_new = text.encode("utf-8"), changed.encode("utf-8")
        if raw_new == raw_old:
            continue
        if len(raw_new) > len(raw_old):
            done.append((text, "(skipped: new text is longer than the old)"))
            continue
        data[start:start + len(raw_old)] = raw_new + b"\0" * (len(raw_old) - len(raw_new))
        done.append((text, changed))
    return done
