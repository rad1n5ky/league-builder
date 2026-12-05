"""Team logos for the app's pages, read from the install (LOGO2.TEX: every logo at 256x256), so logos given
to a team with Relocation show up too. Decoded pictures are cached per pack version in the data folder."""
from __future__ import annotations

import os
import re
import threading

from . import farm
from .logos import LOGO_DIR, MLB_CODES, Pack
from .paths import data_dir

PACK = "LOGO2.TEX"
LEAGUE_PACK = "LEAGUELOGOS.TEX"
_lock = threading.Lock()
_pack: tuple[str, float, Pack] | None = None


def _load(romfs: str) -> tuple[Pack, str]:
    global _pack
    path = os.path.join(romfs, *LOGO_DIR, PACK)
    st = os.stat(path)
    stamp = f"{st.st_mtime_ns}-{st.st_size}"
    if not _pack or _pack[0] != path or _pack[1] != stamp:
        _pack = (path, stamp, Pack(path))
    return _pack[2], stamp


def version(romfs: str) -> str:
    """Changes whenever the logo pack changes, so pages can ask for fresh pictures."""
    try:
        st = os.stat(os.path.join(romfs, *LOGO_DIR, PACK))
        return f"{st.st_mtime_ns}-{st.st_size}"
    except OSError:
        return ""


def key_for_slot(slot: int) -> str | None:
    if 0 <= slot < 30:
        return MLB_CODES[slot]
    lv = farm.level_of(slot)
    return f"{lv}_{farm.CODES[slot]}" if lv else None


def entry(key: str) -> str:
    fam, _, code = key.rpartition("_")
    return f"logo2{fam}_{code}"


def png(romfs: str, key: str, size: int = 96) -> bytes:
    """A PNG of one logo by key ('sea', 'aaa_dur', 'ngl_ant'). KeyError if the install has no such logo."""
    if not re.fullmatch(r"[a-z]+(_[a-z0-9]+)?", key):
        raise KeyError(key)
    size = max(24, min(int(size), 256))
    with _lock:
        pack, stamp = _load(romfs)
        name = entry(key)
        if name not in pack.entries:          # league logos (AL, NL, International League, Eastern League...)
            path = os.path.join(romfs, *LOGO_DIR, LEAGUE_PACK)
            league = Pack(path) if os.path.exists(path) else None
            if not league or name not in league.entries:
                raise KeyError(key)
            pack, stamp = league, "league-" + stamp
        folder = os.path.join(data_dir(), "logocache", stamp)
        path = os.path.join(folder, f"{key}_{size}.png")
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f.read()
        from .texdecode import png as encode
        data = encode(pack, name, size)
        os.makedirs(folder, exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
        return data
