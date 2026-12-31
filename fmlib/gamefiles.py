"""Changing the game's own files safely.

Before a file is changed it is copied to backups\\game-files\\<time>\\ (one folder per action; the last KEEP are kept) and, the first time, to
originals\\ (the stock copy, kept for good). If an earlier backup already holds the file, the oldest one is
taken as the stock copy, since the file may have been changed before this existed. restore_stock() puts every
stock copy back.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import stat
import sys
import time
import zlib

from . import overlay
from .builds import at, is_ps5, rel_in
from .paths import backup_root, default_backup_root, data_dir, game_running


KEEP = 3                                       # game-file backups kept: the last few actions
_STAMP = re.compile(r"(\d{8}-\d{6})(_\d+)?(_added)?$")
_action: dict | None = None                    # {"dest": folder or None} while one user action runs


class GameRunning(RuntimeError):
    pass


@contextlib.contextmanager
def action():
    """Everything changed inside belongs to one user action and shares one backup folder, holding each file as it was
    before the action (a league rebuild changes the same files once per recorded step). Older backups go afterwards."""
    global _action
    if _action is not None:
        yield
        return
    _action = {"dest": None, "ps5": {}}
    try:
        yield
    finally:
        made, ps5, _action = _action["dest"], _action["ps5"], None
        for app0, rels in ps5.items():
            overlay.sync_filelist(app0, sorted(rels))
        if made:
            prune(os.path.dirname(made))


def _kind(romfs: str, name: str) -> str:
    """Stock copies and backups of the two versions' files are kept apart (some files differ), and on PS5 also those of
    each install: one may hold another tool's mods. That takes no space, a PS5 stock copy shares the game's file."""
    if not is_ps5(romfs):
        return name
    return f"{name}-ps5-{zlib.crc32(os.path.normcase(os.path.abspath(romfs)).encode()):08x}"


def save(path: str, data) -> None:
    """Write a game file: always as a new file that takes the old one's place, and never behind a link."""
    overlay.guard(path)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def put(src: str, path: str) -> None:
    """Copy a file into the game, the same way."""
    overlay.guard(path)
    shutil.copy2(src, path + ".tmp")
    os.replace(path + ".tmp", path)


def _new_folder(romfs: str, suffix: str = "") -> str:
    base = os.path.join(backup_root(), _kind(romfs, "game-files"), time.strftime("%Y%m%d-%H%M%S"))
    dest, n = base + suffix, 1
    while os.path.exists(dest):
        n += 1
        dest = f"{base}_{n}{suffix}"
    return dest


def _keep_stock(folder: str) -> None:
    """Before a backup goes: any file in it that has no stock copy yet becomes one (what backup() would have done)."""
    kind = os.path.basename(os.path.dirname(folder)).replace("game-files", "originals")
    for dp, _, files in os.walk(folder):
        for f in files:
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, folder)
            stock = os.path.join(data_dir(), kind, rel)
            if rel != "calls-changed.txt" and not os.path.exists(stock):
                os.makedirs(os.path.dirname(stock), exist_ok=True)
                shutil.copy2(src, stock)


def _remove(folder: str) -> None:
    def again(fn, path, _):                    # Windows won't delete a read-only file
        with contextlib.suppress(OSError):
            os.chmod(path, stat.S_IWRITE)
            fn(path)
    shutil.rmtree(folder, **{"onexc" if sys.version_info >= (3, 12) else "onerror": again})


def prune(root: str, keep: int = KEEP) -> None:
    """Delete all but the newest `keep` game-file backups in this game-files folder, oldest first. Only folders this
    app named are touched, and never save backups. A problem here is never worth failing the change over."""
    with contextlib.suppress(OSError):
        names = sorted(n for n in os.listdir(root) if _STAMP.match(n) and os.path.isdir(os.path.join(root, n)))
        times = sorted({_STAMP.match(n)[1] for n in names})
        gone = set(times[:max(0, len(times) - keep)])
        for n in names:
            if _STAMP.match(n)[1] in gone:
                if not n.endswith("_added"):
                    _keep_stock(os.path.join(root, n))
                _remove(os.path.join(root, n))


def _backup_roots() -> list[str]:
    """The backup folder in use and the app's own, which may still hold older backups."""
    return list(dict.fromkeys(os.path.normpath(d) for d in (backup_root(), default_backup_root())))


def _kinds(root: str) -> list[str]:
    """The folders with backups of game files in a backup folder: game-files, game-files-ps5-..."""
    return [n for n in (os.listdir(root) if os.path.isdir(root) else [])
            if re.fullmatch(r"game-files(-ps5(-[0-9a-f]{8})?)?", n)]


def usage() -> dict:
    """How much space backups use, in bytes: copies of game files, and everything else (saves, players)."""
    def size(d):
        total = 0
        for dp, _, files in os.walk(d):
            for f in files:
                with contextlib.suppress(OSError):
                    total += os.path.getsize(os.path.join(dp, f))
        return total
    roots = _backup_roots()
    game = sum(size(os.path.join(r, k)) for r in roots for k in _kinds(r))
    return {"game": game, "other": sum(size(r) for r in roots) - game}


def clear_backups() -> dict:
    """Delete every game-file backup in both backup folders. Save backups and the stock copies stay."""
    before = usage()["game"]
    for r in _backup_roots():
        for k in _kinds(r):
            prune(os.path.join(r, k), 0)
    return {"freed": before - usage()["game"], **usage()}


def originals_root(romfs: str = "") -> str:
    return os.path.join(data_dir(), _kind(romfs, "originals"))


def _oldest_backup(romfs: str, rel: tuple[str, ...]) -> str | None:
    roots = {os.path.join(d, _kind(romfs, "game-files")) for d in (default_backup_root(), backup_root())}
    for name, root in sorted((n, r) for r in roots if os.path.isdir(r) for n in os.listdir(r)):
        p = os.path.join(root, name, *rel)
        if os.path.isfile(p):
            return p
    return None


def open_for(romfs: str, rels) -> None:
    """PS5 version: make these files changeable without touching the player's own copy (overlay.py)."""
    real = [rel_in(romfs, r) for r in rels]
    overlay.prepare(romfs, real)
    if _action is not None:
        _action["ps5"].setdefault(romfs, set()).update(real)


def backup(romfs: str, rels: list[tuple[str, ...]]) -> str:
    """Back up these romfs files; keep a stock copy of each. Returns the backup folder."""
    running = game_running()
    if running:
        raise GameRunning(f"Close the game first ({running} is running).")
    if _action is None:
        with action():
            return backup(romfs, rels)
    dest = _action["dest"] = _action["dest"] or _new_folder(romfs)
    os.makedirs(dest, exist_ok=True)
    ps5 = is_ps5(romfs)
    if ps5:
        open_for(romfs, rels)
    for rel in rels:
        src = at(romfs, *rel)
        if not os.path.isfile(src):
            raise FileNotFoundError(f"Missing {src}")
        stock = os.path.join(originals_root(romfs), *rel)
        if not os.path.exists(stock):
            os.makedirs(os.path.dirname(stock), exist_ok=True)
            found = _oldest_backup(romfs, rel)
            if ps5 and not found and os.stat(src).st_nlink > 1:
                overlay._link_file(src, stock)               # the player's own file, no disk space: it's never written to
            else:
                shutil.copy2(found or src, stock)
        if ps5 and not _differs(romfs, rel):
            continue                                         # still stock, and the stock copy is kept
        if not os.path.exists(os.path.join(dest, *rel)):             # already there: as it was before this action
            os.makedirs(os.path.join(dest, *rel[:-1]), exist_ok=True)
            shutil.copy2(src, os.path.join(dest, *rel))
    return dest


def stock_files(romfs: str = "") -> list[tuple[str, ...]]:
    root = originals_root(romfs)
    out = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            out.append(tuple(os.path.relpath(os.path.join(dirpath, f), root).split(os.sep)))
    return sorted(out)


_same: dict[tuple, bool] = {}       # (file, size, mtime, stock size, stock mtime) -> same as stock


def _differs(romfs: str, rel: tuple[str, ...]) -> bool:
    import filecmp
    here, stock = at(romfs, *rel), os.path.join(originals_root(romfs), *rel)
    try:
        a, b = os.stat(here), os.stat(stock)
    except OSError:
        return False
    if (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino) and a.st_ino:
        return False                                         # one file, two names
    if a.st_size != b.st_size:
        return True
    key = (os.path.normcase(here), a.st_size, a.st_mtime_ns, b.st_size, b.st_mtime_ns)
    if key not in _same:
        _same[key] = filecmp.cmp(here, stock, shallow=False)
    return not _same[key]


def changed_files(romfs: str) -> list[tuple[str, ...]]:
    """The game files in this install that differ from their stock copy."""
    return [r for r in stock_files(romfs) if _differs(romfs, r)]


# Files this app added to an install (the game has no stock copy); restoring stock removes them.
def _added_path() -> str:
    return os.path.join(data_dir(), "added-files.json")


def _added_all() -> dict:
    import json
    try:
        with open(_added_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def added_files(romfs: str) -> list[tuple[str, ...]]:
    key = os.path.normcase(os.path.abspath(romfs))
    return [tuple(r.split("/")) for r in _added_all().get(key, [])
            if os.path.isfile(at(romfs, *r.split("/")))]


def record_added(romfs: str, rels: list[tuple[str, ...]]) -> None:
    import json
    allf = _added_all()
    key = os.path.normcase(os.path.abspath(romfs))
    cur = set(allf.get(key, [])) | {"/".join(r) for r in rels}
    allf[key] = sorted(cur)
    with open(_added_path() + ".tmp", "w", encoding="utf-8") as f:
        json.dump(allf, f, indent=1)
    os.replace(_added_path() + ".tmp", _added_path())


def _remove_added(romfs: str) -> list[str]:
    import json
    rels = added_files(romfs)
    if rels:
        dest = _new_folder(romfs, "_added")
        if is_ps5(romfs):
            open_for(romfs, rels)
        for rel in rels:
            src = at(romfs, *rel)
            os.makedirs(os.path.join(dest, *rel[:-1]), exist_ok=True)
            shutil.move(src, os.path.join(dest, *rel))
            d = os.path.dirname(src)
            while os.path.normcase(d) != os.path.normcase(romfs) and os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
                d = os.path.dirname(d)
    allf = _added_all()
    allf.pop(os.path.normcase(os.path.abspath(romfs)), None)
    if os.path.exists(_added_path()):
        with open(_added_path(), "w", encoding="utf-8") as f:
            json.dump(allf, f, indent=1)
    return ["/".join(r) + " (removed)" for r in rels]


def restore_stock(romfs: str, keep_added: bool = False) -> list[str]:
    """Put back the stock copy of every changed file (after backing up the current files), and take out files this
    app added. Returns the files restored or removed."""
    rels = changed_files(romfs)
    out = []
    if rels:
        backup(romfs, rels)
        for rel in rels:
            put(os.path.join(originals_root(romfs), *rel), at(romfs, *rel))
        out = ["/".join(r) for r in rels]
    return out if keep_added else out + _remove_added(romfs)


def adopt_as_stock(romfs: str, rels: list[tuple[str, ...]] | None = None) -> list[str]:
    """This install's copies become the stock copies, for every file that differs (when the stock copies were
    taken from an install that already had other mods), or just for `rels`. The replaced copies are kept in
    backups."""
    rels = changed_files(romfs) if rels is None else [r for r in rels if _differs(romfs, r)]
    if not rels:
        return []
    keep = os.path.join(backup_root(), "replaced-stock-copies", time.strftime("%Y%m%d-%H%M%S"))
    for rel in rels:
        stock = os.path.join(originals_root(romfs), *rel)
        os.makedirs(os.path.join(keep, *rel[:-1]), exist_ok=True)
        shutil.copy2(stock, os.path.join(keep, *rel))
        shutil.copy2(at(romfs, *rel), stock + ".tmp")        # replaced, not written to: it may share the game's file
        os.replace(stock + ".tmp", stock)
    _same.clear()
    return ["/".join(r) for r in rels]
