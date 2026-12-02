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

from . import __version__, audio
from .parks import HIDDEN, NOTES as PARK_NOTES, PARKS, status as park_status
from .save import SaveError
from .paths import EXE_NAMES, GAME_PROCESSES, backup_root, data_dir, game_running, settings_path  # noqa: F401
from .rosters import Rosters
from .teams import DIVISIONS, LEAGUES

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "index.html")
HOST, PORT = "127.0.0.1", 8765


def load_settings() -> dict:
    try:
        with open(settings_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"game_folder": ""}


def store_settings(s: dict) -> None:
    with open(settings_path(), "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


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
        exe = st.get("game_exe") or find_game_exe(st.get("game_folder", ""))
        parks = [p | {"status": park_status(p["id"]), "note": PARK_NOTES.get(p["id"], "")}
                 for p in PARKS if p["id"] not in HIDDEN]
        out = {"version": __version__, "settings": st, "parks": parks, "divisions": DIVISIONS, "leagues": LEAGUES,
               "game_exe": exe if exe and os.path.isfile(exe) else None, "game_running": game_running(),
               "game_found": bool(romfs)}
        if not romfs:
            out["error"] = "Choose your game folder in Settings (the folder with game\\romfs inside)."
            return out
        try:
            r = Rosters(romfs)
        except (OSError, ValueError) as e:
            out["error"] = f"Couldn't read the game's roster files: {e}"
            return out
        out["teams"] = [t.__dict__ | {"full": t.full, "level": t.level()} for t in r.teams.teams]
        out["branding"] = branding_info(romfs, r.teams.teams)
        return out

    def edit_team(self, index: int, changes: dict) -> dict:
        return self.edit_teams({str(index): changes})

    def edit_teams(self, edits: dict) -> dict:
        """{team index: {field: value}}, saved together."""
        allowed = {"park", "city", "name", "short"}
        clean = {}
        for i, changes in edits.items():
            c = {k: v for k, v in changes.items() if k in allowed}
            if "park" in c:
                c["park"] = int(c["park"])
            if c:
                clean[int(i)] = c
        if not clean:
            return {"error": "Nothing to save."}
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        Rosters(romfs).set_many(clean)
        return {"ok": True, "saved": len(clean)}


def _apply_parks(self, folder: str) -> dict:
    """Copy the home parks set here into a franchise save (a new franchise doesn't take them from the roster
    files). Only the parks change; the save is backed up first."""
    from .save import FranchiseSave
    from .teams import Teams
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        return {"error": "Set your game folder in Settings first."}
    if not folder:
        return {"error": "Choose the franchise save folder first."}
    running = game_running()
    if running:
        return {"error": f"Close the game first ({running} is running)."}
    roster = Rosters(romfs).teams.teams
    s = FranchiseSave(folder)
    teams = Teams(s.db)
    todo = [(i, roster[i].park) for i in range(30) if roster[i].park != 65535 and teams.teams[i].park != roster[i].park]
    if not todo:
        return {"ok": True, "message": "That franchise already has these home parks."}
    backup = s.backup(backup_root())
    for i, park in todo:
        teams.set(teams.teams[i], park=park)
    s.write()
    self.settings["save_folder"] = folder
    store_settings(self.settings)
    names = ", ".join(f"{teams.teams[i].full} → {next((p['name'] for p in PARKS if p['id'] == park), park)}" for i, park in todo)
    return {"ok": True, "message": f"Home parks set in {s.label}: {names}. Backup: {backup}"}


State.apply_parks = _apply_parks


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
        t = Rosters(romfs).teams.teams[slot]
        r = branding.fix_calls(romfs, slot, t.city, t.name, t.audio_location, t.audio_name)
        return {"ok": True, "message": f"{r['lines']} lines that named the {r['old']} now name the {t.name}, go generic "
                                       f"or stay quiet. List: {r['report']}"}
    return {"error": "Unknown action."}


State.branding = _branding


LEVEL_ORDER = ["MLB", "Triple-A", "Double-A", "Single-A", "Negro Leagues", "College", "World Baseball Classic",
               "High school", "Other"]
# Logos with no team row in the roster file, named by hand. Negro Leagues codes not listed are shown by code.
NAMES = {
    "ngl": {"bal": "Baltimore Elite Giants", "bbb": "Birmingham Black Barons", "cag": "Chicago American Giants",
            "ds": "Detroit Stars", "hdc": "Hilldale Club", "hsg": "Homestead Grays", "inc": "Indianapolis Clowns",
            "kcm": "Kansas City Monarchs", "nwe": "Newark Eagles", "nyc": "New York Cubans", "sls": "St. Louis Stars"},
    "wbc": {"aus": "Australia", "bra": "Brazil", "can": "Canada", "cht": "Chinese Taipei", "col": "Colombia",
            "cub": "Cuba", "cze": "Czech Republic", "dr": "Dominican Republic", "gb": "Great Britain",
            "isr": "Israel", "ita": "Italy", "jap": "Japan", "kor": "Korea", "mex": "Mexico", "net": "Netherlands",
            "nic": "Nicaragua", "pan": "Panama", "pr": "Puerto Rico", "usa": "United States", "ven": "Venezuela"},
    "ms": {"cai": "Cairo Cats", "lim": "Lima Lemurs", "liw": "Liechtenstein Whales", "lon": "London Lords",
           "nop": "New Orleans Pinheads", "ss": "Seoul Singers", "tok": "Tokyo Kaiju"},
    "": {"al": "AL All-Stars", "nl": "NL All-Stars", "usa": "Team USA", "wld": "Team World"},
}


def branding_info(romfs: str, teams) -> dict:
    """What the relocation tools need: logo sources (named, in level order), uniforms, rally names, stock copies."""
    from . import branding, gamefiles
    from . import commentary as C
    rows = {"aaa": range(35, 65), "aa": range(65, 95), "a": range(95, 125), "uni": range(135, 154),
            "hs": range(131, 135), "": list(range(32, 35)) + list(range(125, 129))}
    out = {"logo_sources": [], "uniforms": {}, "rally": [], "changed_files": len(gamefiles.stock_files())}
    try:
        srcs = []
        for src in branding.logo_sources(romfs):
            fam, code = src["family"], src["code"]
            level = src["level"]
            if fam == "" and code in branding.MLB_CODES:
                cities, nicks = C.MLB[branding.MLB_CODES.index(code)]
                label = f"{cities[0]} {nicks[0]}"
            else:
                if fam == "":
                    level = "Other"
                label = NAMES.get(fam, {}).get(code)
                if not label and fam in rows:
                    t = next((t for t in teams if t.index in rows[fam] and t.short.strip().lower() == code), None)
                    label = t.full if t else None
                label = label or code.upper()
            srcs.append(src | {"label": label, "level": level})
        srcs.sort(key=lambda s: (LEVEL_ORDER.index(s["level"]) if s["level"] in LEVEL_ORDER else 99, s["label"]))
        out["logo_sources"] = srcs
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
                        for k in ("game_folder", "game_exe", "team_font"):
                            if k in body:
                                state.settings[k] = str(body[k]).strip().strip('"')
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
                    if self.path == "/api/apply-parks":
                        return self._send(200, state.apply_parks(str(body.get("save_folder", "")).strip().strip('"')))
                    if self.path == "/api/realign":
                        from . import realign
                        romfs = audio.find_romfs(state.settings.get("game_folder", ""))
                        if not romfs:
                            return self._send(200, {"error": "Set your game folder in Settings first."})
                        return self._send(200, {"ok": True, **realign.swap(romfs, int(body["a"]), int(body["b"]))})
                    if self.path == "/api/teams":
                        return self._send(200, state.edit_teams(body.get("edits", {})))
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
