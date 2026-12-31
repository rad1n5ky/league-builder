"""Changing game files in FastballX without ever changing the player's own copy of the game.

FastballX's game/app0 holds small folders and links (Windows junctions) to the folders of the player's copy. A file
opened for writing behind a link would change that copy. So before a file changes, every link on the way to it is
"opened": it becomes a real folder holding a link for each sub-folder and a hard link for each file (no disk space, no
copying; files are copied only when the two folders are on different disks). A changed file is then always written as
a new file that takes the old one's place (save, put), which leaves the player's copy as it was: nothing here, or in
any caller, opens a game file for writing.

What was opened is kept in league-builder-links.json next to app0. close() turns the folders back into links once their
files are as they were; FastballX's own Repair and updates need that (they stop at a real folder where they expect a link).
"""
from __future__ import annotations

import errno
import filecmp
import json
import os
import shutil
import stat

from . import builds

RECORD = "league-builder-links.json"
NEW, OLD = ".lb-new", ".lb-old"
FILELIST = "FILELIST_PS5.BIN"


def is_link(path: str) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)


def _link_folder(link: str, target: str) -> None:
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(target, link)
    else:
        os.symlink(target, link)


def _own(path: str) -> bool:
    """Whether the folder this lies in is app0's own, with no link on the way to it: only there may anything be moved
    or deleted. FastballX can put its links back while changes are in, and then the same path leads into the player's copy."""
    app0 = _app0_of(path)
    d = os.path.dirname(os.path.abspath(path))
    while app0 and not is_link(d) and os.path.isdir(d):
        if os.path.normcase(d) == os.path.normcase(app0):
            return True
        d = os.path.dirname(d)
    return False


def _require_own(path: str) -> None:
    if not _own(path):
        raise builds.ReadOnlyGame(f"{path} leads to your own copy of the game, so it was left alone.")


def _unlink_folder(link: str) -> None:
    """Take a link away; what it leads to stays as it is."""
    _require_own(link)
    if not is_link(link):
        raise builds.ReadOnlyGame(f"{link} isn't a link.")
    if os.name == "nt" and not os.path.islink(link):
        os.rmdir(link)                                   # on a junction this removes the junction only
    else:
        os.unlink(link)


def _link_file(src: str, dst: str) -> None:
    try:
        os.link(src, dst)
    except OSError as e:
        if e.errno == errno.ENOSPC:
            raise
        shutil.copy2(src, dst)                           # another disk, or a file system without hard links


def _remove(folder: str) -> None:
    """Delete a folder made by open_folder(). Links in it go as links: nothing behind one is touched."""
    _require_own(folder)
    if is_link(folder):
        return _unlink_folder(folder)
    for e in list(os.scandir(folder)):
        if is_link(e.path):
            _unlink_folder(e.path)
        elif e.is_dir(follow_symlinks=False):
            _remove(e.path)
        else:
            os.unlink(e.path)
    os.rmdir(folder)


# ---------- what was opened ----------
def _record_path(app0: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(app0)), RECORD)


def opened(app0: str) -> dict[str, str]:
    """{folder inside app0: the folder of the player's copy it was linked to}"""
    try:
        with open(_record_path(app0), encoding="utf-8") as f:
            j = json.load(f)
        return dict(j) if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _store(app0: str, j: dict) -> None:
    path = _record_path(app0)
    if not j:
        if os.path.exists(path):
            os.remove(path)
        return
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(j, f, indent=1)
    os.replace(path + ".tmp", path)


def _forget(app0: str, rel: str) -> None:
    j = opened(app0)
    if j.pop(rel, None) is not None:
        _store(app0, j)


# ---------- opening ----------
def require_install(app0: str) -> None:
    """Only a FastballX install may be changed: not the player's copy itself."""
    game = os.path.dirname(os.path.abspath(app0))
    if os.path.basename(os.path.abspath(app0)).lower() != "app0" or not os.path.isfile(os.path.join(game, "mlb26.exe")) \
            or is_link(app0):
        raise builds.ReadOnlyGame("That's your own copy of the PS5 game, which League Builder never changes. Set the game folder "
                                  "to FastballX's own folder (the one with FastballX.exe).")


def _open_folder(app0: str, rel: str) -> None:
    link = os.path.join(app0, *rel.split("/"))
    _require_own(link)
    target = os.path.realpath(link)
    for left in (link + NEW, link + OLD):                # from a run that was cut short
        if os.path.lexists(left):
            _remove(left)
    os.mkdir(link + NEW)
    try:
        for e in os.scandir(target):
            into = os.path.join(link + NEW, e.name)
            if e.is_dir():
                _link_folder(into, os.path.realpath(e.path))
            else:
                _link_file(e.path, into)
    except BaseException:
        _remove(link + NEW)
        raise
    _store(app0, opened(app0) | {rel: target})           # first, so an interruption below can be put right
    _unlink_folder(link)
    os.rename(link + NEW, link)


def _repair(app0: str) -> None:
    """Finish what an interruption left: a folder that was taken away but not yet put back."""
    for rel, target in sorted(opened(app0).items()):
        p = os.path.join(app0, *rel.split("/"))
        if is_link(p) or not _own(p):
            _forget(app0, rel)                           # linked again meanwhile, by FastballX or an interrupted open
            continue
        if os.path.lexists(p):
            continue
        if os.path.isdir(p + NEW):
            os.rename(p + NEW, p)
        elif os.path.isdir(p + OLD):
            os.rename(p + OLD, p)
        elif os.path.isdir(os.path.dirname(p)):
            _link_folder(p, target)


def recover(folder: str) -> None:
    """Called when League Builder looks at an install: put right a folder an interrupted change left missing."""
    root = builds.install_root(folder)
    app0 = os.path.join(root, "game", "app0") if root else ""
    if app0 and os.path.isdir(app0) and opened(app0):
        _repair(app0)


def prepare(app0: str, rels) -> None:
    """Make every folder on the way to these files (paths as they are in app0) a real one."""
    require_install(app0)
    _repair(app0)
    done = set()
    for rel in rels:
        for n in range(1, len(rel)):
            part = "/".join(rel[:n])
            if part in done:
                continue
            p = os.path.join(app0, *rel[:n])
            if is_link(p):
                _open_folder(app0, part)
            elif not os.path.isdir(p):
                os.mkdir(p)
            done.add(part)


def _app0_of(path: str) -> str | None:
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.basename(d).lower() == "app0":
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def guard(path: str) -> None:
    """Refuse to put a file behind a link. Nothing to check outside a PS5 install."""
    app0 = _app0_of(path)
    d = os.path.dirname(os.path.abspath(path))
    if app0 is None:
        while os.path.dirname(d) != d:
            if os.path.isfile(os.path.join(d, "eboot.bin")) and os.path.isdir(os.path.join(d, "PS5")):
                require_install(d)
            d = os.path.dirname(d)
        return
    require_install(app0)
    while True:
        if is_link(d):
            raise builds.ReadOnlyGame(f"{path} is behind a link to your own copy of the game, so it wasn't changed. "
                                      "Please report this to the developer.")
        if os.path.normcase(d) == os.path.normcase(app0):
            return
        d = os.path.dirname(d)


# ---------- closing ----------
def _untouched(folder: str, target: str) -> bool:
    here, there = {e.name: e for e in os.scandir(folder)}, {e.name: e for e in os.scandir(target)}
    if set(here) != set(there):
        return False
    for name, e in here.items():
        t = there[name].path
        if is_link(e.path):
            if os.path.normcase(os.path.realpath(e.path)) != os.path.normcase(os.path.realpath(t)):
                return False
        elif e.is_dir(follow_symlinks=False) or os.path.isdir(t):
            return False                                 # a sub-folder that's still open
        elif not os.path.samefile(e.path, t) and not filecmp.cmp(e.path, t, shallow=False):
            return False
    return True


def close(app0: str) -> list[str]:
    """Turn every opened folder whose files are as in the player's copy back into a link. Returns those still open."""
    require_install(app0)
    _repair(app0)
    j = opened(app0)
    for rel in sorted(j, key=lambda r: -r.count("/")):
        p, target = os.path.join(app0, *rel.split("/")), j[rel]
        if not is_link(p):
            if not os.path.isdir(target) or not os.path.isdir(p) or not _untouched(p, target):
                continue
            _require_own(p)
            os.rename(p, p + OLD)
            _link_folder(p, target)
            _remove(p + OLD)
        _forget(app0, rel)
    return sorted(opened(app0))


# ---------- the game's list of its files ----------
def sync_filelist(app0: str, rels) -> bool:
    """Keep FILELIST_PS5.BIN (its own copy in app0) right for these files: size changed, file added or gone."""
    path = os.path.join(app0, FILELIST)
    if not os.path.isfile(path) or is_link(path):
        return False
    with open(path, "rb") as f:
        old = f.read()
    head, _, rest = old.partition(b"\0")
    width, _, body = rest.partition(b"\0")
    rows = {}
    for r in body.split(b"\r"):
        if r:
            name, size, end = r.split(b"\0")
            rows[name] = size
    if not head.isdigit() or int(head) != len(rows):
        return False                                     # not the list this was written for
    for rel in rels:
        name, p = "/".join(rel).encode(), os.path.join(app0, *rel)
        if os.path.isfile(p):
            rows[name] = str(os.path.getsize(p)).encode()
        else:
            rows.pop(name, None)
    longest = max(int(width), max(map(len, rows)))
    new = b"%d\0%d\0" % (len(rows), longest) + b"".join(n + b"\0" + s + b"\0\r" for n, s in sorted(rows.items()))
    if new == old:
        return False
    with open(path + ".tmp", "wb") as f:
        f.write(new)
    os.replace(path + ".tmp", path)
    return True
