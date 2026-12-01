"""Local app: a small web server on 127.0.0.1 that serves the UI and edits saves.

    python -m fmlib app
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, audio, season
from .parks import PARKS
from .save import FranchiseSave, SaveError
from .teams import DIVISIONS, LEAGUES, Teams

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "index.html")
HOST, PORT = "127.0.0.1", 8765
GAME_PROCESSES = {"mlb.exe", "fastball.exe"}
# Fields confirmed in-game. Others can be edited only with "untested edits" switched on.
TESTED = {"park"}


def settings_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "ShowFranchiseManager")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


def load_settings() -> dict:
    try:
        with open(settings_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"save_folder": "", "game_folder": "", "allow_untested": False}


def store_settings(s: dict) -> None:
    with open(settings_path(), "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


def game_running() -> str | None:
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return next((p for p in GAME_PROCESSES if f'"{p}"' in out), None)


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.settings = load_settings()

    def snapshot(self) -> dict:
        st = self.settings
        romfs = audio.find_romfs(st.get("game_folder", "")) if st.get("game_folder") else None
        cities, names = audio.load(romfs)
        out = {"version": __version__, "settings": st, "parks": PARKS, "divisions": DIVISIONS, "leagues": LEAGUES,
               "cities": cities, "nicknames": names, "game_found": bool(romfs), "tested": sorted(TESTED)}
        if not st.get("save_folder"):
            out["error"] = "Choose your franchise save folder (the FRAN... folder) in Settings."
            return out
        try:
            s = FranchiseSave(st["save_folder"])
        except (OSError, SaveError, ValueError) as e:
            out["error"] = f"Couldn't open the save: {e}"
            return out
        teams = Teams(s.db)
        out["save"] = {"label": s.label, **season.info(s.db)}
        out["teams"] = [t.__dict__ | {"full": t.full, "level": t.level()} for t in teams.teams]
        try:
            out["standings"] = season.standings(s.db, teams.teams)
        except KeyError:
            out["standings"] = []
        return out

    def edit_team(self, index: int, changes: dict) -> dict:
        st = self.settings
        allowed = {"park", "city", "name", "short", "league", "division", "audio_location", "audio_name"}
        changes = {k: v for k, v in changes.items() if k in allowed}
        untested = set(changes) - TESTED
        if untested and not st.get("allow_untested"):
            return {"error": f"{', '.join(sorted(untested))} not yet tested in-game. Turn on untested edits in Settings."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        s = FranchiseSave(st["save_folder"])
        teams = Teams(s.db)
        team = teams.teams[index]
        for k in ("park", "league", "division", "audio_location", "audio_name"):
            if k in changes:
                changes[k] = int(changes[k])
        backup = s.backup(os.path.normpath(st["save_folder"]) + "_backups")
        teams.set(team, **changes)
        s.write()
        return {"ok": True, "backup": backup}


def make_handler(state: State):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def _local(self):
            # Refuse requests from other sites in the browser (only this page may call the API).
            origin = self.headers.get("Origin")
            return origin in (None, f"http://{HOST}:{PORT}", f"http://localhost:{PORT}")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                with open(UI, "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if self.path == "/api/state":
                with state.lock:
                    return self._send(200, state.snapshot())
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._local():
                return self._send(403, {"error": "forbidden"})
            try:
                body = self._body()
                with state.lock:
                    if self.path == "/api/settings":
                        for k in ("save_folder", "game_folder"):
                            if k in body:
                                state.settings[k] = str(body[k]).strip().strip('"')
                        if "allow_untested" in body:
                            state.settings["allow_untested"] = bool(body["allow_untested"])
                        store_settings(state.settings)
                        return self._send(200, {"ok": True})
                    if self.path == "/api/team":
                        return self._send(200, state.edit_team(int(body["index"]), body.get("changes", {})))
            except (OSError, SaveError, ValueError, KeyError) as e:
                return self._send(200, {"error": str(e)})
            self._send(404, {"error": "not found"})

    return Handler


def run(open_browser: bool = True) -> None:
    state = State()
    server = ThreadingHTTPServer((HOST, PORT), make_handler(state))
    url = f"http://{HOST}:{PORT}/"
    print(f"Show Franchise Manager {__version__} running at {url}  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run("--no-browser" not in sys.argv)
