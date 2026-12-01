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


def restore_stock(romfs: str) -> list[str]:
    """Put every stock copy back (after backing up the current files). Returns the files restored."""
    rels = [r for r in stock_files() if os.path.isfile(os.path.join(romfs, *r))]
    if not rels:
        return []
    backup(romfs, rels)
    for rel in rels:
        shutil.copy2(os.path.join(originals_root(), *rel), os.path.join(romfs, *rel))
    return ["/".join(r) for r in rels]
