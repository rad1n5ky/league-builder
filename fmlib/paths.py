"""Where the app keeps its own files, and whether the game is running."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile

GAME_PROCESSES = {"mlb.exe", "fastball.exe", "mlb26.exe"}   # mlb26.exe: the PS5 version


OLD_FOLDERS = ("ShowFranchiseManager",)


def data_dir() -> str:
    """The app's own folder. The first time, an earlier version's folder is moved here (settings, league records,
    stock copies and backups all come along)."""
    from . import DATA_FOLDER
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, DATA_FOLDER)
    if not os.path.isdir(folder):
        for old in OLD_FOLDERS:
            src = os.path.join(base, old)
            if os.path.isdir(src):
                try:
                    os.rename(src, folder)
                except OSError:
                    import shutil
                    shutil.copytree(src, folder, dirs_exist_ok=True)
                break
    os.makedirs(folder, exist_ok=True)
    return folder


def settings_path() -> str:
    return os.path.join(data_dir(), "settings.json")


def default_backup_root() -> str:
    return os.path.join(data_dir(), "backups")


def backup_root() -> str:
    """Where backups go: the folder picked in Settings, or the app's own. Never inside the game's save directory.
    A picked folder that can't be reached is an error, so nothing is changed without its backup."""
    try:
        with open(settings_path(), encoding="utf-8") as f:
            picked = json.load(f).get("backup_folder") or ""
    except (OSError, ValueError, AttributeError):
        picked = ""
    if not picked:
        return default_backup_root()
    try:
        os.makedirs(picked, exist_ok=True)
    except OSError:
        raise OSError(f"The backup folder {picked} can't be reached, so nothing was changed. Connect that drive, or "
                      "pick another backup folder in Settings.") from None
    return picked


def check_backup_folder(folder: str, keep_out: list[str]) -> str:
    """A backup folder typed in Settings, checked and made ready ("" = the app's own). `keep_out`: the game's folders."""
    folder = os.path.expandvars(folder.strip().strip('"').strip())
    if not folder:
        return ""
    if not os.path.isabs(folder):
        raise ValueError("Backup folder: type the full path, such as D:\\League Builder backups.")
    folder = os.path.normpath(folder)
    low = lambda d: os.path.normcase(os.path.realpath(d)).rstrip("\\/") + os.sep
    if low(folder) == low(default_backup_root()):
        return ""
    if any(low(folder).startswith(low(d)) for d in keep_out if d):
        raise ValueError("Backup folder: pick one outside the game and its saves.")
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
    except OSError:
        raise ValueError(f"Backup folder: can't write to {folder}.") from None
    return folder


def game_running() -> str | None:
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return next((p for p in GAME_PROCESSES if f'"{p}"' in out), None)


EXE_NAMES = ("FastballX.exe", "Fastball.exe", "mlb.exe")   # launcher first, then the game itself

