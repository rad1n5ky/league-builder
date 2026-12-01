"""Franchise save container: a slot folder holding SAVE_000 (zlib-compressed LE90 databases)
and SAVEINFO (168 bytes: label, timestamp, SHA-256 of the compressed SAVE_000)."""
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


class FranchiseSave:
    def __init__(self, folder: str):
        self.folder = folder
        self.data_path = os.path.join(folder, "SAVE_000")
        self.info_path = os.path.join(folder, "SAVEINFO")
        with open(self.data_path, "rb") as f:
            packed = f.read()
        with open(self.info_path, "rb") as f:
            self.info = bytearray(f.read())
        if len(self.info) != SAVEINFO_SIZE:
            raise SaveError(f"SAVEINFO is {len(self.info)} bytes, expected {SAVEINFO_SIZE}")
        if hashlib.sha256(packed).digest() != bytes(self.info[HASH_AT:HASH_AT + 32]):
            raise SaveError("checksum mismatch: the game may still be writing this save; try again in a minute")
        self.unpacked_size = None
        raw = zlib.decompress(packed)
        self.unpacked_size = len(raw)
        self.db = LE90File(raw)

    @property
    def label(self) -> str:
        return self.info[:LABEL_SIZE].split(b"\0")[0].decode("latin-1")

    @property
    def timestamp(self) -> int:
        return struct.unpack_from("<I", self.info, LABEL_SIZE)[0]

    def backup(self, backup_root: str) -> str:
        """Copy the slot folder to backup_root/<slot>_<time> before any write."""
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
        for name, data in (("SAVE_000", packed), ("SAVEINFO", bytes(info))):
            tmp = os.path.join(out, name + ".tmp")
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, os.path.join(out, name))
        self.info = info
