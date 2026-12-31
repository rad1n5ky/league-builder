"""Franchise save container: a slot folder holding SAVE_000 (zlib-compressed LE90 databases) and its label.

Switch version: SAVEINFO, 168 bytes: label, timestamp, SHA-256 of the compressed SAVE_000.
PS5 version:    TITLE, the label with its final zero, and META, the same SHA-256. SAVE_000 is the same in both.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import struct
import time
import zlib

from .le90 import LE90File

SAVEINFO_SIZE = 168
LABEL_SIZE = 128
HASH_AT = 0x88


class SaveError(Exception):
    pass


def is_slot(files) -> bool:
    """Whether a folder with these file names has a save's label, in either version's form."""
    return "SAVEINFO" in files or ("TITLE" in files and "META" in files)


def slot_time(folder: str) -> float:
    """When the game (or League Builder) last wrote this save."""
    info = os.path.join(folder, "SAVEINFO")
    return os.path.getmtime(info if os.path.exists(info) else os.path.join(folder, "META"))


KINDS = {"CARR": "a Road to the Show save", "ROST": "a saved roster", "SETT": "your settings",
         "PLYA": "your player/audio settings"}


def franchise_slots(folder: str) -> list[str]:
    """Every franchise slot folder (FRAN...) at or under this folder (a few levels deep)."""
    folder = os.path.normpath(folder.strip().strip('"'))
    slots = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if not d.lower().endswith("_backups")]
        base = os.path.basename(dp).upper()
        if base.startswith("FRAN") and "_" not in base and is_slot(fn):
            slots.append(dp)
        if dp.count(os.sep) - folder.count(os.sep) >= 3:
            dn[:] = []
    return slots


def save_root(folder: str) -> str:
    """The folder to watch for franchises: a FRAN... folder's parent, or the folder itself."""
    folder = os.path.normpath(folder.strip().strip('"'))
    if os.path.basename(folder).upper().startswith("FRAN") and os.path.exists(os.path.join(folder, "SAVE_000")):
        return os.path.dirname(folder)
    for rel in (("_sd", "savedata"), ("game", "_sd", "savedata")):         # FastballX's folder, or its game folder
        if os.path.isdir(os.path.join(folder, *rel)):
            return os.path.join(folder, *rel)
    return folder


def resolve_folder(folder: str) -> str:
    """Accept a FRAN... slot folder, or a folder above it (picks the newest FRAN... slot)."""
    folder = os.path.normpath(folder.strip().strip('"'))
    name = os.path.basename(folder).upper()
    if os.path.exists(os.path.join(folder, "SAVE_000")):
        kind = next((v for k, v in KINDS.items() if name.startswith(k)), None)
        if kind:
            raise SaveError(f"That folder is {kind}, not a franchise. Pick the FRAN... folder next to it.")
        return folder
    slots = franchise_slots(folder)
    if not slots:
        raise SaveError("No franchise save (FRAN... folder) found there.")
    return max(slots, key=slot_time)


def save_slots(folder: str, prefix: str) -> list[str]:
    """Every save slot folder of one kind (ROST..., CPLY...) at or under this folder (a few levels deep)."""
    folder = os.path.normpath(folder.strip().strip('"'))
    slots = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if not d.lower().endswith("_backups")]
        base = os.path.basename(dp).upper()
        if base.startswith(prefix) and "_" not in base and is_slot(fn) and "SAVE_000" in fn:
            slots.append(dp)
        if dp.count(os.sep) - folder.count(os.sep) >= 3:
            dn[:] = []
    return slots


def _bytes(folder: str, name: str) -> bytes:
    try:
        with open(os.path.join(folder, name), "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise SaveError(f"{os.path.basename(folder)} is incomplete: {name} is missing.") from None


class SaveSlot:
    """Any save slot folder (franchise, roster, exported player). `info` always has the SAVEINFO form; `ps5` says
    whether the label is written as TITLE + META."""

    def __init__(self, folder: str):
        self._open(os.path.normpath(folder))

    def _open(self, folder: str) -> None:
        if not os.path.exists(os.path.join(folder, "SAVE_000")):
            raise SaveError(f"No save in {folder}.")
        self.folder = folder
        self.data_path = os.path.join(folder, "SAVE_000")
        self.ps5 = not os.path.exists(os.path.join(folder, "SAVEINFO"))
        with open(self.data_path, "rb") as f:
            packed = f.read()
        self.info = self._read_ps5(folder) if self.ps5 else bytearray(_bytes(folder, "SAVEINFO"))
        if len(self.info) != SAVEINFO_SIZE:
            raise SaveError(f"SAVEINFO is {len(self.info)} bytes, expected {SAVEINFO_SIZE}")
        if hashlib.sha256(packed).digest() != bytes(self.info[HASH_AT:HASH_AT + 32]):
            raise SaveError("checksum mismatch: the game may still be writing this save; try again in a minute")
        self.unpacked_size = None
        raw = zlib.decompress(packed)
        self.unpacked_size = len(raw)
        self.db = LE90File(raw)

    @staticmethod
    def _read_ps5(folder: str) -> bytearray:
        title, meta = _bytes(folder, "TITLE"), _bytes(folder, "META")
        if b"\0" not in title or title.index(b"\0") >= LABEL_SIZE or len(meta) != 32:
            raise SaveError("this save's label isn't in a form League Builder knows")
        when = int(os.path.getmtime(os.path.join(folder, "META")))
        return bytearray(title[:title.index(b"\0")].ljust(LABEL_SIZE, b"\0") + struct.pack("<II", when, 0) + meta)

    @property
    def label(self) -> str:
        return self.info[:LABEL_SIZE].split(b"\0")[0].decode("latin-1")

    @property
    def timestamp(self) -> int:
        return struct.unpack_from("<I", self.info, LABEL_SIZE)[0]

    def backup(self, backup_root: str) -> str:
        """Copy the slot folder to backup_root/<slot>_<time> before any write.
        backup_root must be outside the game's save directory."""
        base = os.path.join(backup_root, f"{os.path.basename(os.path.normpath(self.folder))}_{time.strftime('%Y%m%d-%H%M%S')}")
        dest, n = base, 1
        while os.path.exists(dest):
            n += 1
            dest = f"{base}_{n}"
        shutil.copytree(self.folder, dest)
        return dest

    def write(self, folder: str | None = None) -> None:
        """Recompress and write SAVE_000 + SAVEINFO (to `folder`, default in place)."""
        raw = bytes(self.db.raw)
        if len(raw) != self.unpacked_size:
            raise SaveError("save size changed; refusing to write")
        packed = zlib.compress(raw, 9)
        if zlib.decompress(packed) != raw:
            raise SaveError("recompression check failed")
        info = bytearray(self.info)
        info[HASH_AT:HASH_AT + 32] = hashlib.sha256(packed).digest()
        out = folder or self.folder
        os.makedirs(out, exist_ok=True)
        label = [("TITLE", bytes(info[:LABEL_SIZE]).split(b"\0")[0] + b"\0"), ("META", bytes(info[HASH_AT:]))]
        for name, data in [("SAVE_000", packed)] + (label if self.ps5 else [("SAVEINFO", bytes(info))]):
            tmp = os.path.join(out, name + ".tmp")
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, os.path.join(out, name))
        self.info = info


class FranchiseSave(SaveSlot):
    def __init__(self, folder: str):
        self._open(resolve_folder(folder))
