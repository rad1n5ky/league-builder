"""Changing the game's own files safely.

Before a file is changed it is copied to backups\\game-files\\<time>\\ (every change) and, the first time, to
originals\\ (the stock copy, kept for good). If an earlier backup already holds the file, the oldest one is
taken as the stock copy, since the file may have been changed before this existed. restore_stock() puts every
stock copy back.
"""
from __future__ import annotations

import os
import shutil
import time

from .paths import backup_root, data_dir, game_running


class GameRunning(RuntimeError):
    pass


def originals_root() -> str:
    return os.path.join(data_dir(), "originals")


def _oldest_backup(rel: tuple[str, ...]) -> str | None:
    root = os.path.join(backup_root(), "game-files")
    if not os.path.isdir(root):
        return None
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name, *rel)
        if os.path.isfile(p):
            return p
    return None


def backup(romfs: str, rels: list[tuple[str, ...]]) -> str:
    """Back up these romfs files; keep a stock copy of each. Returns the backup folder."""
    running = game_running()
    if running:
        raise GameRunning(f"Close the game first ({running} is running).")
    base = os.path.join(backup_root(), "game-files", time.strftime("%Y%m%d-%H%M%S"))
    dest, n = base, 1
    while os.path.exists(dest):
        n += 1
        dest = f"{base}_{n}"
    for rel in rels:
        src = os.path.join(romfs, *rel)
        if not os.path.isfile(src):
            raise FileNotFoundError(f"Missing {src}")
        stock = os.path.join(originals_root(), *rel)
        if not os.path.exists(stock):
            os.makedirs(os.path.dirname(stock), exist_ok=True)
            shutil.copy2(_oldest_backup(rel) or src, stock)
        os.makedirs(os.path.join(dest, *rel[:-1]), exist_ok=True)
        shutil.copy2(src, os.path.join(dest, *rel))
    return dest


def stock_files() -> list[tuple[str, ...]]:
    root = originals_root()
    out = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            out.append(tuple(os.path.relpath(os.path.join(dirpath, f), root).split(os.sep)))
    return sorted(out)


_same: dict[tuple, bool] = {}       # (file, size, mtime, stock size, stock mtime) -> same as stock


def _differs(romfs: str, rel: tuple[str, ...]) -> bool:
    import filecmp
    here, stock = os.path.join(romfs, *rel), os.path.join(originals_root(), *rel)
    try:
        a, b = os.stat(here), os.stat(stock)
    except OSError:
        return False
    if a.st_size != b.st_size:
        return True
    key = (os.path.normcase(here), a.st_size, a.st_mtime_ns, b.st_size, b.st_mtime_ns)
    if key not in _same:
        _same[key] = filecmp.cmp(here, stock, shallow=False)
    return not _same[key]


def changed_files(romfs: str) -> list[tuple[str, ...]]:
    """The game files in this install that differ from their stock copy."""
    return [r for r in stock_files() if _differs(romfs, r)]


def restore_stock(romfs: str) -> list[str]:
    """Put back the stock copy of every changed file (after backing up the current files). Returns the files restored."""
    rels = changed_files(romfs)
    if not rels:
        return []
    backup(romfs, rels)
    for rel in rels:
        shutil.copy2(os.path.join(originals_root(), *rel), os.path.join(romfs, *rel))
    return ["/".join(r) for r in rels]


def adopt_as_stock(romfs: str) -> list[str]:
    """This install's copies become the stock copies, for every file that differs (when the stock copies were
    taken from an install that already had other mods). The replaced copies are kept in backups."""
    rels = changed_files(romfs)
    if not rels:
        return []
    keep = os.path.join(backup_root(), "replaced-stock-copies", time.strftime("%Y%m%d-%H%M%S"))
    for rel in rels:
        stock = os.path.join(originals_root(), *rel)
        os.makedirs(os.path.join(keep, *rel[:-1]), exist_ok=True)
        shutil.copy2(stock, os.path.join(keep, *rel))
        shutil.copy2(os.path.join(romfs, *rel), stock)
    _same.clear()
    return ["/".join(r) for r in rels]
