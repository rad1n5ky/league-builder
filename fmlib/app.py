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
# park: TEST1/TEST2. city, name, short: Nashville Stars test (scoreboard, graphics, menus).
# audio_location/audio_name: written fine but the announcers ignore them on a stock team (not working yet).
TESTED = {"park", "city", "name", "short"}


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


EXE_NAMES = ("Fastball.exe", "mlb.exe")   # launcher first, then the game itself


def find_game_exe(game_folder: str) -> str | None:
    """Find the PC port's exe under the game folder (a few levels deep), skipping the game data."""
    if not game_folder or not os.path.isdir(game_folder):
        return None
    found = {}
    root_depth = os.path.normpath(game_folder).count(os.sep)
    for dp, dn, fn in os.walk(game_folder):
        dn[:] = [d for d in dn if d.lower() not in ("romfs", "exefs", "profile", "save", "logs")]
        if os.path.normpath(dp).count(os.sep) - root_depth >= 3:
            dn[:] = []
        for f in fn:
            for name in EXE_NAMES:
                if f.lower() == name.lower() and name not in found:
                    found[name] = os.path.join(dp, f)
    return next((found[n] for n in EXE_NAMES if n in found), None)


def launch_game(exe: str) -> None:
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True, creationflags=flags)


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.settings = load_settings()

    def snapshot(self) -> dict:
        st = self.settings
        romfs = audio.find_romfs(st.get("game_folder", "")) if st.get("game_folder") else None
        cities, names = audio.load(romfs)
        exe = st.get("game_exe") or find_game_exe(st.get("game_folder", ""))
        out = {"version": __version__, "settings": st, "parks": PARKS, "divisions": DIVISIONS, "leagues": LEAGUES,
               "game_exe": exe if exe and os.path.isfile(exe) else None, "game_running": game_running(),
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
        out["save"] = {"label": s.label, "folder": s.folder, **season.info(s.db)}
        if romfs:
            out["branding"] = branding_info(romfs, teams.teams)
        out["teams"] = [t.__dict__ | {"full": t.full, "level": t.level()} for t in teams.teams]
        try:
            out["standings"] = season.standings(s.db, teams.teams)
        except KeyError:
            out["standings"] = []
        return out

    def edit_team(self, index: int, changes: dict) -> dict:
        st = self.settings
        allowed = {"park", "city", "name", "short", "league", "division", "audio_location", "audio_name",
                   "custom_type", "year_edited"}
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

        for k in ("park", "league", "division", "audio_location", "audio_name", "custom_type", "year_edited"):
            if k in changes:
                changes[k] = int(changes[k])
        backup = s.backup(backup_root())
        teams.set(team, **changes)
        s.write()
        return {"ok": True, "backup": backup}


def _branding(self, body: dict) -> dict:
    from . import branding
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        return {"error": "Set your game folder in Settings first."}
    slot, action, value = int(body["index"]), body.get("action"), body.get("value")
    if not 0 <= slot < 30:
        return {"error": "These tools are for Major League slots."}
    if action == "logos":
        done = branding.apply_logos(romfs, slot, str(value))
        return {"ok": True, "message": f"{len(done)} logo images now show the {value.upper()} logo."}
    if action == "uniforms":
        mu, mr = branding.swap_uniforms(romfs, slot, int(value))
        return {"ok": True, "message": f"Swapped {mu} uniforms and {mr} wear rules."}
    if action == "rally":
        text = branding.set_rally(romfs, slot, str(value))
        return {"ok": True, "message": f'The matchup screen now says "Go, {text.replace("^e^", "")}!"'}
    if action == "calls":
        t = Teams(FranchiseSave(self.settings["save_folder"]).db).teams[slot]
        r = branding.fix_calls(romfs, slot, t.city, t.name, t.audio_location, t.audio_name)
        return {"ok": True, "message": f"{r['lines']} lines that named the {r['old']} now name the {t.name}, go generic "
                                       f"or stay quiet. List: {r['report']}"}
    return {"error": "Unknown action."}


State.branding = _branding


def branding_info(romfs: str, teams) -> dict:
    """What the relocation tools need: logo sources, who wears which uniforms, rally names, stock copies."""
    from . import branding, gamefiles
    from . import commentary as C
    ranges = {"aaa": range(35, 65), "aa": range(65, 95), "a": range(95, 125)}
    out = {"logo_sources": [], "uniforms": {}, "rally": [], "changed_files": len(gamefiles.stock_files())}
    try:
        for src in branding.logo_sources(romfs):
            fam, code = src["family"], src["code"]
            label = code.upper()
            if fam == "" and code in branding.MLB_CODES:
                cities, nicks = C.MLB[branding.MLB_CODES.index(code)]
                label = f"{cities[0]} {nicks[0]}"
            elif fam in ranges:
                t = next((t for t in teams if t.index in ranges[fam] and t.short.strip().lower() == code), None)
                label = t.full if t else label
            out["logo_sources"].append(src | {"label": label})
        out["uniforms"] = branding.uniform_sets(romfs)
        out["rally"] = branding.rally_names(romfs)
    except (OSError, ValueError) as e:
        out["error"] = str(e)
    return out


FONT_TYPES = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}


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
            if self.path == "/font/team":
                path = state.settings.get("team_font") or os.path.join(os.path.dirname(UI), "fonts", "Anton-Regular.ttf")
                ext = os.path.splitext(path)[1].lower()
                if ext not in FONT_TYPES or not os.path.isfile(path):
                    path, ext = os.path.join(os.path.dirname(UI), "fonts", "Anton-Regular.ttf"), ".ttf"
                with open(path, "rb") as f:
                    return self._send(200, f.read(), FONT_TYPES[ext])
            if self.path == "/api/status":
                return self._send(200, {"game_running": game_running()})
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
                        for k in ("save_folder", "game_folder", "game_exe", "team_font"):
                            if k in body:
                                state.settings[k] = str(body[k]).strip().strip('"')
                        if "allow_untested" in body:
                            state.settings["allow_untested"] = bool(body["allow_untested"])
                        store_settings(state.settings)
                        return self._send(200, {"ok": True})
                    if self.path == "/api/launch":
                        if game_running():
                            return self._send(200, {"error": "The game is already running."})
                        exe = state.settings.get("game_exe") or find_game_exe(state.settings.get("game_folder", ""))
                        if not exe or not os.path.isfile(exe):
                            return self._send(200, {"error": "Couldn't find the game's exe. Check the game folder in Settings."})
                        launch_game(exe)
                        return self._send(200, {"ok": True, "exe": exe})
                    if self.path == "/api/branding":
                        return self._send(200, state.branding(body))
                    if self.path == "/api/restore":
                        from . import gamefiles
                        romfs = audio.find_romfs(state.settings.get("game_folder", ""))
                        if not romfs:
                            return self._send(200, {"error": "Set your game folder in Settings first."})
                        return self._send(200, {"ok": True, "files": gamefiles.restore_stock(romfs)})
                    if self.path == "/api/team":
                        return self._send(200, state.edit_team(int(body["index"]), body.get("changes", {})))
            except (OSError, SaveError, ValueError, KeyError, RuntimeError) as e:
                return self._send(200, {"error": str(e)})
            self._send(404, {"error": "not found"})

    return Handler


def run(open_browser: bool = True) -> None:
    state = State()
    server = ThreadingHTTPServer((HOST, PORT), make_handler(state))
    url = f"http://{HOST}:{PORT}/"
    print(f"The Show Manager {__version__} running at {url}  (Ctrl+C to stop)")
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
