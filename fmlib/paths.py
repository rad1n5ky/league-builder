"""Where the app keeps its own files, and whether the game is running."""
from __future__ import annotations

import os
import subprocess

GAME_PROCESSES = {"mlb.exe", "fastball.exe"}


def data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "ShowFranchiseManager")
    os.makedirs(folder, exist_ok=True)
    return folder


def settings_path() -> str:
    return os.path.join(data_dir(), "settings.json")


def backup_root() -> str:
    """Backups live in the app's own folder, never inside the game's save directory."""
    return os.path.join(data_dir(), "backups")


def game_running() -> str | None:
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return next((p for p in GAME_PROCESSES if f'"{p}"' in out), None)


EXE_NAMES = ("Fastball.exe", "mlb.exe")   # launcher first, then the game itself

