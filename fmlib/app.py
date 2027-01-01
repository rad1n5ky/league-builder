"""Local app: a small web server on 127.0.0.1 that serves the UI and edits saves.

    python -m fmlib app
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, audio, builds, league
from .parks import HIDDEN, NOTES as PARK_NOTES, PARKS, status as park_status
from .save import SaveError, franchise_slots, save_root, slot_time
from .paths import EXE_NAMES, GAME_PROCESSES, backup_root, check_backup_folder, default_backup_root, data_dir, game_running, settings_path  # noqa: F401
from .rosters import Rosters
from .teams import DIVISIONS, LEAGUES

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "index.html")
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
PACK_FIRST = {"/api/branding", "/api/clubswap", "/api/uniimport", "/api/franchise/realign", "/api/realign",
              "/api/levelswap", "/api/farm", "/api/teams", "/api/team"}
ARTWORK = {"/icon": "icon", "/banner": "banner", "/cats": "cats",      # address -> file name in assets
           **{f"/league/{k}": f"league_{k}" for k in ("il", "pcl", "el", "sl", "tl", "mwl", "nwl", "sal", "milb")}}
ICON_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon"}


def asset_dirs() -> list[str]:
    """Where artwork is looked for: an assets folder next to the packaged exe first (so it can be changed without
    rebuilding), then the one that ships with the app."""
    dirs = []
    if getattr(sys, "frozen", False):
        dirs.append(os.path.join(os.path.dirname(sys.executable), "assets"))
    dirs.append(ASSETS)
    return dirs


def asset_file(name: str) -> str | None:
    """assets/<name>.svg, .png or .ico if it has been added, else None."""
    for folder in asset_dirs():
        for ext in ICON_TYPES:
            path = os.path.join(folder, name + ext)
            if os.path.isfile(path):
                return path
    return None


def icon_file() -> str | None:
    return asset_file("icon")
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
    x = builds.install_root(game_folder)          # FastballX: its launcher starts the game (never mlb26.exe itself)
    if x:
        return os.path.join(x, "FastballX.exe")
    found = {}
    root_depth = os.path.normpath(game_folder).count(os.sep)
    for dp, dn, fn in os.walk(game_folder):
        dn[:] = [d for d in dn if d.lower() not in ("romfs", "exefs", "profile", "save", "logs", "app0", "_sd", "engine")]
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
        self.notices: list[dict] = []
        self.watch: dict = {"kind": "off", "text": "Starting…", "at": ""}

    def ps5(self) -> bool:
        return builds.is_ps5(audio.find_romfs(self.settings.get("game_folder", "")))

    def ps5_stock(self) -> bool:
        """A PS5 install without league changes of its own. A franchise there may come from a relocated Switch league."""
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        return builds.is_ps5(romfs) and not league.load(romfs)["steps"]

    def snapshot(self) -> dict:
        st = self.settings
        from . import overlay
        overlay.recover(st.get("game_folder", ""))
        romfs = audio.find_romfs(st.get("game_folder", "")) if st.get("game_folder") else None
        exe = st.get("game_exe") or find_game_exe(st.get("game_folder", ""))
        parks = [p | {"status": park_status(p["id"]), "note": PARK_NOTES.get(p["id"], "")}
                 for p in PARKS if p["id"] not in HIDDEN]
        out = {"version": __version__, "has_icon": bool(icon_file()), "settings": st, "default_backups": default_backup_root(), "parks": parks, "divisions": DIVISIONS, "leagues": LEAGUES,
               "game_exe": exe if exe and os.path.isfile(exe) else None, "game_running": game_running(),
               "game_found": bool(romfs)}
        if not romfs:
            out["error"] = "Choose your game folder in Settings (Fastball or FastballX's own folder)."
            return out
        try:
            r = Rosters(romfs)
        except (OSError, ValueError) as e:
            out["error"] = f"Couldn't read the game's roster files: {e}"
            return out
        out["teams"] = [t.__dict__ | {"full": t.full, "level": t.level()} for t in r.teams.teams]
        out["ps5"] = builds.is_ps5(romfs)
        out["branding"] = branding_info(romfs, r.teams.teams)
        from . import farm
        j = league.load(romfs)
        out["league"] = {"name": j.get("name", ""), "complete": j.get("complete", False),
                         "outside": league.outside_changes(romfs),
                         "steps": [x.get("label", x.get("op")) for x in j["steps"]],
                         "borrowed": j.get("borrowed", [])}
        from . import logoview
        out["logo_version"] = logoview.version(romfs)
        from . import singlea
        out["farm"] = {"levels": list(farm.LEVELS), "names": farm.LEVEL_NAMES, "affiliates": farm.AFFILIATES,
                       "leagues": farm.LEAGUES, "pack": singlea.installed(romfs), "pack_slots": singlea.pack_slots(romfs)}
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
        r = Rosters(romfs)
        before = {i: r.teams.teams[i].full for i in clean}
        r.set_many(clean)
        parts = []
        for i, c in clean.items():
            t = r.teams.teams[i]
            bits = [f"now {t.full}"] if t.full != before[i] else []
            if "short" in c:
                bits.append(t.short)
            if "park" in c:
                bits.append(f"park {_park_label(c['park'], i)}")
            parts.append(f"{before[i]}: " + ", ".join(bits))
        league.record(romfs, {"op": "teams", "edits": {str(i): c for i, c in clean.items()}}, "; ".join(parts))
        return {"ok": True, "saved": len(clean)}

    def realign(self, a: int, b: int) -> dict:
        from . import realign
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        r = realign.swap(romfs, a, b)
        league.record(romfs, {"op": "realign", "a": a, "b": b}, f"Realign: {r['a']} and {r['b']} swap places")
        from . import farm as _farm
        league.flag_uniforms(romfs, perm={a: b, b: a} | _farm.org_perm(a, b))
        return {"ok": True, **r}

    def farm(self, wanted: dict) -> dict:
        from . import farm
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        teams = Rosters(romfs).teams.teams
        moves = [f"{teams[int(m)].full} {farm.LEVEL_NAMES[lv]}: {teams[int(c)].full}"
                 for lv, picks in wanted.items() for m, c in picks.items()
                 if farm.AFFILIATES[lv][int(m)] != int(c)]
        r = farm.assign(romfs, wanted)
        perm = {}
        for lv, picks in wanted.items():
            for m, c in picks.items():
                if farm.AFFILIATES[lv][int(m)] != int(c):
                    perm[farm.AFFILIATES[lv][int(m)]] = int(c)
        if perm:
            league.flag_uniforms(romfs, perm=perm)
        if r.get("moved"):
            league.record(romfs, {"op": "farm", "wanted": wanted}, "Farm systems: " + "; ".join(moves))
        return {"ok": True, **r}

    PACK_STEP = {"op": "pack", "name": "singlea", "label": "High-A uniform pack"}

    def _with_pack(self, steps: list[dict]) -> list[dict]:
        """The High-A uniform pack is always in, first (High-A clubs have no uniforms in the game otherwise)."""
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        from . import singlea
        rest = [x for x in steps if x.get("op") != "pack"]
        return [dict(self.PACK_STEP)] + rest if romfs and not builds.is_ps5(romfs) and singlea.available(romfs) else rest

    def ensure_pack(self) -> dict:
        """Put the pack in if it isn't (a rebuild: stock, the pack, then every recorded change). {} when nothing to do."""
        from . import singlea
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs or builds.is_ps5(romfs) or singlea.installed(romfs) or not singlea.available(romfs) or game_running():
            return {}
        return self.set_pack(True)

    def restore_all(self) -> dict:
        """Restore stock files (the button): stock, then the High-A uniform pack."""
        r = self.restore(keep_added=False)
        if r.get("error"):
            return r
        steps = self._with_pack([])
        if steps:
            out = self._replay(steps)
            if out.get("error"):
                return out
            romfs = audio.find_romfs(self.settings.get("game_folder", ""))
            league.mark_current(romfs)
        if self.ps5():
            from . import overlay
            left = overlay.close(audio.find_romfs(self.settings.get("game_folder", "")))
            if left:
                r["note"] = ("These folders also hold files changed by something else, so they weren't linked back to your copy of "
                             "the game: " + ", ".join(left))
        return r

    def restore(self, keep_added: bool = False) -> dict:
        from . import gamefiles
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        files = gamefiles.restore_stock(romfs, keep_added)
        league.reset(romfs, league.load(romfs).get("name", ""))
        league.mark_current(romfs)
        return {"ok": True, "files": files}

    def club_swap(self, mlb: int, club: int) -> dict:
        from . import clubswap
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        r = clubswap.swap(romfs, mlb, club)
        league.record(romfs, {"op": "clubswap", "mlb": mlb, "club": club},
                      f"Relocation swap: {r['mlb']} and {r['club']} ({r['level']})")
        if r.get("uniforms") == -1:
            league.flag_uniforms(romfs, add=[mlb])
        else:
            league.flag_uniforms(romfs, perm={mlb: club, club: mlb})
        return {"ok": True, **r}

    def level_swap(self, a: int, b: int) -> dict:
        from . import farm
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        r = farm.level_swap(romfs, a, b)
        league.record(romfs, {"op": "levelswap", "a": a, "b": b},
                      f"Level swap: {r['a']} ({r['levels'][0]}) and {r['b']} ({r['levels'][1]})")
        if r.get("uniforms") == -1:
            league.flag_uniforms(romfs, add=[x for x in (a, b) if farm.level_of(x) != "a"])
        else:
            league.flag_uniforms(romfs, perm={a: b, b: a})
        return {"ok": True, **r}

    def run_step(self, step: dict) -> dict:
        op = step.get("op")
        if op == "pack":
            from . import singlea
            romfs = audio.find_romfs(self.settings.get("game_folder", ""))
            if step.get("name") != "singlea":
                return {"error": f"Unknown pack {step.get('name')!r}."}
            r = singlea.install(romfs)
            league.record(romfs, {"op": "pack", "name": "singlea"}, "High-A uniform pack")
            return {"ok": True, **r}
        if op == "levelswap":
            return self.level_swap(int(step["a"]), int(step["b"]))
        if op == "clubswap":
            return self.club_swap(int(step["mlb"]), int(step["club"]))
        if op == "uniimport":
            return self.import_uniform({k: step[k] for k in ("index", "uid", "name", "kind")})
        if op == "teams":
            return self.edit_teams(step["edits"])
        if op == "branding":
            return self.branding({k: step[k] for k in ("index", "action", "value")})
        if op == "realign":
            return self.realign(int(step["a"]), int(step["b"]))
        if op == "farm":
            return self.farm(step["wanted"])
        return {"error": f"Unknown step {op!r}."}

    def _replay(self, steps: list[dict]) -> dict:
        skipped = []
        for n, step in enumerate(steps, 1):
            if self.ps5() and (step.get("op") == "pack" or (step.get("op") == "uniimport" and not self._ps5_uniform(step))):
                skipped.append(step.get("label", step.get("op")))
                continue
            try:
                out = self.run_step(step)
            except Exception as e:                       # report it; never stop half-way without saying so
                out = {"error": f"{type(e).__name__}: {e}"}
            if out.get("error"):
                return {"error": f"Step {n} ({step.get('label', step.get('op'))}) failed: {out['error']}. "
                                 f"The first {n - 1} steps were applied.", "applied": n - 1}
        return {"ok": True, "applied": len(steps) - len(skipped)} | ({"skipped": skipped} if skipped else {})

    @staticmethod
    def _ps5_uniform(step: dict) -> bool:
        from . import uniimport
        return uniimport.is_ps5_set(str(step.get("uid", "")))

    def import_league(self, preset: dict) -> dict:
        """Load a league file. If this install's own league changes are in place, they're removed first (back to
        stock); if they're gone already (another tool reset the files) or there are none, the league is built on
        top of the files as they are, so other tools' mods are kept."""
        steps = self._with_pack(league.check(preset))
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        j = league.load(romfs)
        on_top = not j["steps"] or (bool(league.outside_changes(romfs)) and not j.get("unfinished"))
        if not on_top:
            r = self.restore(keep_added=any(x.get("op") == "pack" for x in steps))
            if r.get("error"):
                return r
        league.reset(romfs, str(preset.get("name", "")))
        r = self._replay(steps)
        if r.get("error"):
            league.keep_unfinished(romfs, steps, str(preset.get("name", "")))
            return r
        league.mark_current(romfs)
        return r | {"name": preset.get("name", ""), "on_top": on_top}

    def remove_step(self, index: int) -> dict:
        """Take one recorded change out: back to stock, then every other change again."""
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        name = league.load(romfs).get("name", "")
        steps = league.without(romfs, index)
        steps = self._with_pack(steps)
        r = self.restore(keep_added=any(x.get("op") == "pack" for x in steps))
        if r.get("error"):
            return r
        league.reset(romfs, name)
        out = self._replay(steps)
        if out.get("error"):
            league.keep_unfinished(romfs, steps, name)
            return out
        league.mark_current(romfs)
        return out

    def set_pack(self, on: bool) -> dict:
        """Add or take out the High-A uniform pack: back to stock, the pack first, then every change again."""
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        j = league.load(romfs)
        steps = self._with_pack(j["steps"]) if on else [x for x in j["steps"] if x.get("op") != "pack"]
        r = self.restore(keep_added=on)
        if r.get("error"):
            return r
        league.reset(romfs, j.get("name", ""))
        out = self._replay(steps)
        if out.get("error"):
            league.keep_unfinished(romfs, steps, j.get("name", ""))
            return out
        league.mark_current(romfs)
        return out

    def rebuild_league(self) -> dict:
        """After another tool rewrote some game files (Mod the Show Manager's Apply writes whole packs: stock plus
        its mods): those files become the new base, every other file goes back to stock, and every recorded change
        is made again on top. Files this app added (the High-A pack) stay."""
        from . import gamefiles
        romfs = audio.find_romfs(self.settings.get("game_folder", ""))
        if not romfs:
            return {"error": "Set your game folder in Settings first."}
        running = game_running()
        if running:
            return {"error": f"Close the game first ({running} is running)."}
        j = league.load(romfs)
        steps = [{k: v for k, v in x.items() if k != "label"} | {"label": x.get("label", "")} for x in j["steps"]]
        steps = self._with_pack(steps)
        if not steps:
            return {"error": "No changes recorded to rebuild."}
        # files another tool rewrote become the new base; after our own unfinished rebuild there are none to keep
        outside = [] if league.is_unfinished(romfs) else [tuple(f.split("/")) for f in league.outside_changes(romfs)]
        adopted = gamefiles.adopt_as_stock(romfs, outside)
        r = self.restore(keep_added=True)
        if r.get("error"):
            return r
        league.reset(romfs, j.get("name", ""))
        r = self._replay(steps) | {"adopted": adopted}
        if r.get("error"):
            league.keep_unfinished(romfs, steps, j.get("name", ""))
            return r
        league.mark_current(romfs)
        return r


def _park_label(park: int, slot: int) -> str:
    if park == 65535:
        return "usual"
    return next((p["name"] for p in PARKS if p["id"] == park), f"#{park}")


def _apply_parks(self, folder: str, remember: bool = True) -> dict:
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
        return {"ok": True, "changed": 0, "label": s.label, "message": "That franchise already has these home parks."}
    backup = s.backup(backup_root())
    for i, park in todo:
        teams.set(teams.teams[i], park=park)
    s.write()
    if remember:
        self.settings["save_folder"] = folder
        if not self.settings.get("save_root"):
            _set_save_root(self, save_root(folder))
        store_settings(self.settings)
    names = ", ".join(f"{teams.teams[i].full} → {next((p['name'] for p in PARKS if p['id'] == park), park)}" for i, park in todo)
    return {"ok": True, "changed": len(todo), "label": s.label,
            "message": f"Home parks set in {s.label}: {names}. Backup: {backup}"}


def _inside(path: str, folder: str) -> bool:
    if not path or not folder:
        return False
    a, b = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def _follow_game_folder(self, old_game: str) -> None:
    """When the game folder changes, the exe and save folder that belonged to the old one follow it."""
    new_game = self.settings.get("game_folder", "")
    if not new_game or os.path.normcase(os.path.abspath(new_game)) == os.path.normcase(os.path.abspath(old_game or "")):
        return
    if _inside(self.settings.get("game_exe", ""), old_game) or not self.settings.get("game_exe"):
        self.settings["game_exe"] = ""                      # found automatically in the new folder
    root = self.settings.get("save_root", "")
    if not root or _inside(root, old_game):
        _set_save_root(self, builds.saves_folder(new_game))   # watched once the game creates it


def _set_save_root(self, root: str) -> None:
    self.settings["save_root"] = root
    self.settings.pop("known_franchises", None)


def _short_label(label: str) -> str:
    """A franchise save's name is its teams then its date; the date is enough."""
    import re
    m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})\s*$", label)
    return m.group(1) if m else label[:40]


def _fresh(save) -> bool:
    """A new franchise: first season (SEASONYEAR 0) and no games played. A franchise at spring training of a later
    season also has no games, but it's only changed when asked (Settings → Franchise under way)."""
    g = save.db.table("D_GAME_OPTIONS").rows[0]
    if g.get("SEASONYEAR", 0) != 0:
        return False
    t = save.db.table("D_TEAM_STATS")
    return sum(r["GAMES"] for r in t.rows[:30]) == 0


def _watch_once(self) -> None:
    """Once the game is closed, give every franchise that hasn't played a game yet the home parks set here.
    Franchises under way are never touched. Each save is only opened again after the game has written to it."""
    import time as _t
    from .save import FranchiseSave
    root = self.settings.get("save_root")

    def status(kind, text, short=None):
        self.watch = {"kind": kind, "text": text, "short": short or text, "at": _t.strftime("%H:%M:%S")}

    if self.ps5_stock():
        return status("off", "No league changes on this PS5 install, so new franchises keep the game's own parks", "PS5 version")
    if not self.settings.get("auto_parks", True):
        return status("off", "Automatic home parks are off", "Auto parks off")
    if not root:
        return status("off", "Not watching for new franchises: set the game save folder in Settings", "Not watching saves")
    if not os.path.isdir(root):
        return status("wait", "Waiting for the game to create its save folder", "Waiting for saves")
    if game_running():
        return status("wait", "Game running: new franchises get their home parks when it closes", "Game running")
    seen = self.__dict__.setdefault("_seen", {})          # slot -> SAVEINFO time when last checked
    slots = franchise_slots(root)
    if any(seen.get(x) != _mtime(x) for x in slots):
        status("busy", "Checking franchises…", "Checking saves…")
    for slot in slots:
        try:
            mtime = slot_time(slot)
        except OSError:
            continue
        if seen.get(slot) == mtime:
            continue
        try:
            fresh = _fresh(FranchiseSave(slot))
            r = self.apply_parks(slot, remember=False) if fresh else {}
        except SaveError as e:
            if "checksum" in str(e):
                continue                      # still being written; next time
            r = {"error": str(e)}
        except (OSError, ValueError, KeyError) as e:
            r = {"error": str(e)}
        try:
            seen[slot] = slot_time(slot)
        except OSError:
            pass
        if r.get("error"):
            self.notices.append({"kind": "bad", "text": f"A new franchise's home parks couldn't be set: {r['error']}"})
        elif r.get("changed"):
            self.notices.append({"kind": "ok", "text": f"New franchise ({_short_label(r['label'])}): home parks set for "
                                                       f"{r['changed']} team{'s' if r['changed'] != 1 else ''}. "
                                                       "It's ready to play."})
            self.last_applied = f"Home parks set in the franchise from {_short_label(r['label'])} at {_t.strftime('%H:%M')}"
    n = len(slots)
    done = getattr(self, "last_applied", "")
    status("ok", f"Watching {n} franchise{'s' if n != 1 else ''}" + (f" · {done}" if done else " · nothing to do"),
           "Watching saves")


def _mtime(slot: str) -> float | None:
    try:
        return slot_time(slot)
    except OSError:
        return None


def _watch_loop(state) -> None:
    import time
    while True:
        try:
            with state.lock:
                state.watch_once()
        except Exception as e:                        # never let the watcher die
            state.notices.append({"kind": "bad", "text": f"Franchise watcher: {e}"})
        time.sleep(5)


State.apply_parks = _apply_parks

MODES = {2: "Spring training", 4: "Regular season", 7: "Postseason", 9: "Offseason"}


def _franchises(self) -> dict:
    """Every franchise in the save folder, newest first, with where it is in its season."""
    from . import franchise as FR
    from .save import FranchiseSave
    root = self.settings.get("save_root", "")
    if not root or not os.path.isdir(root):
        return {"error": "Set the game save folder in Settings first."}
    out = []
    for slot in sorted(franchise_slots(root), key=lambda x: _mtime(x) or 0, reverse=True):
        try:
            s = FranchiseSave(slot)
            p = FR.phase(s)
            names = FR.teams(s)
            out.append({"folder": slot, "label": s.label, "phase": MODES.get(p["mode"], f"Phase {p['mode']}"),
                        "under_way": bool(s.db.table("D_GAME_OPTIONS").rows[0].get("SEASONYEAR", 0)),
                        "games": p["games"], "ready": p["ready"], "teams": names[:30],
                        "user": names[p["user"]] if p["user"] is not None and p["user"] < len(names) else ""})
        except (SaveError, OSError, ValueError, KeyError) as e:
            out.append({"folder": slot, "label": os.path.basename(slot), "error": str(e)})
    return {"ok": True, "franchises": out}


def _open_franchise(self, folder: str):
    from . import franchise as FR
    from .save import FranchiseSave
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        raise SaveError("Set your game folder in Settings first.")
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    if not folder:
        raise SaveError("Pick a franchise first.")
    s = FranchiseSave(folder)
    FR.struct_check(s)
    FR.require_between_seasons(s)
    return romfs, s


def _franchise_update(self, folder: str, apply: bool) -> dict:
    """Bring a franchise's teams in line with the league: names, cities, abbreviations, parks."""
    from . import franchise as FR
    if self.ps5_stock():                              # its stock files would undo a league brought from the Switch version
        return {"ok": True, "changes": [], "applied": False}
    romfs, s = self._open_franchise(folder)
    before = FR.nicknames(s)
    changes = FR.relocate(s, Rosters(romfs).dbs[0])
    for c in changes:
        if c["park"]:
            c["park"] = [_park_label(x, c["slot"]) for x in c["park"]]
    if not apply or not changes:
        return {"ok": True, "changes": changes, "applied": False, "label": s.label}
    backup = s.backup(backup_root())
    FR.relabel(s, before)
    s.write()
    return {"ok": True, "changes": changes, "applied": True, "label": s.label, "backup": backup}


def _franchise_realign(self, folder: str, a: int, b: int) -> dict:
    """Swap two teams (with their farm systems) in a franchise and in the game files together."""
    from . import franchise as FR
    romfs, s = self._open_franchise(folder)
    before = FR.nicknames(s)
    pending = FR.relocate(s, Rosters(romfs).dbs[0])   # carry in edits not yet in the franchise, so both line up
    r = FR.realign(s, a, b)
    backup = s.backup(backup_root())
    FR.relabel(s, before)
    files = self.realign(a, b)
    if files.get("error"):
        return files
    try:
        s.write()
    except Exception as e:                            # keep the save and the game files matched
        from . import realign as RG
        RG.swap(romfs, a, b)
        league.record(romfs, {"op": "realign", "a": a, "b": b}, "Realign undone: the franchise couldn't be saved")
        return {"error": f"The franchise couldn't be saved ({e}). Nothing was changed: the game files were swapped back."}
    from .save import FranchiseSave as _FS
    check = FR.teams(_FS(s.folder))
    if check[a] != r["b"] or check[b] != r["a"]:
        return {"error": "The franchise didn't take the swap. Restore it from " + backup + " and tell the developer."}
    return {"ok": True, **r, "carried": len(pending), "label": s.label, "backup": backup, "files": files}


def _under_way(self) -> list[str]:
    """Franchises past their first season in the save folder (a realign in the game files only wouldn't move their players)."""
    from .save import FranchiseSave
    root = self.settings.get("save_root", "")
    out = []
    for slot in franchise_slots(root) if root and os.path.isdir(root) else []:
        try:
            s = FranchiseSave(slot)
            if s.db.table("D_GAME_OPTIONS").rows[0].get("SEASONYEAR", 0):
                out.append(s.label)
        except (SaveError, OSError, ValueError, KeyError):
            pass
    return out


State.under_way = _under_way
State.franchises = _franchises
State._open_franchise = _open_franchise
State.franchise_update = _franchise_update
State.franchise_realign = _franchise_realign
State.watch_once = _watch_once


def _open_coaches(self, folder: str):
    """A franchise for the Coaches tab: any point in the season, but never while the game is running."""
    from . import franchise as FR
    from .save import FranchiseSave
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    if not folder:
        raise SaveError("Pick a franchise first.")
    s = FranchiseSave(folder)
    FR.struct_check(s)
    return s


def _coaches_load(self, folder: str) -> dict:
    from . import coaches
    s = self._open_coaches(folder)
    return {"ok": True, "label": s.label, **coaches.load(s)}


def _coaches_apply(self, folder: str, plan: dict) -> dict:
    """Change coaching staffs and coaches in a franchise save: backed up first, checked after writing."""
    from . import coaches
    from .save import FranchiseSave
    s = self._open_coaches(folder)
    summary = coaches.apply(s, plan or {})            # validates everything before changing anything
    backup = s.backup(backup_root())
    before = bytes(s.db.raw)
    s.write()
    if bytes(FranchiseSave(folder).db.raw) != before:
        raise SaveError(f"The save didn't read back as written. Your backup is in {backup}.")
    return {"ok": True, "backup": backup, **summary}


State._open_coaches = _open_coaches
State.coaches_load = _coaches_load
State.coaches_apply = _coaches_apply


def _players_list(self) -> dict:
    from . import created
    root = self.settings.get("save_root", "")
    if not root or not os.path.isdir(root):
        return {"error": "Set the game save folder in Settings first."}
    return {"ok": True, "rosters": created.rosters(root), "exports": created.exports(root),
            "meta": {**created.load_meta(), "new_player": {b: created.new_summary(b) for b in created.BODIES}}}


def _open_players(self, folder: str):
    from . import created
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    if not folder:
        raise SaveError("Pick a saved roster first.")
    return created.open_roster(folder)


def _players_load(self, folder: str) -> dict:
    from . import created
    s = self._open_players(folder)
    return {"ok": True, **created.load(s)}


def _players_apply(self, folder: str, plan: dict) -> dict:
    """Change created players in a saved roster: backed up first, checked after writing."""
    from . import created
    s = self._open_players(folder)
    summary = created.apply(s, plan or {})
    backup = s.backup(backup_root())
    before = bytes(s.db.raw)
    s.write()
    if bytes(created.open_roster(folder).db.raw) != before:
        raise SaveError(f"The roster didn't read back as written. Your backup is in {backup}.")
    return {"ok": True, "backup": backup, **summary}


State.players_list = _players_list
State._open_players = _open_players
State.players_load = _players_load
State.players_apply = _players_apply


def _export_load(self, folder: str) -> dict:
    from . import created
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    return {"ok": True, **created.load_export(created.open_export(folder))}


def _export_apply(self, folder: str, edits: dict) -> dict:
    from . import created
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    s = created.open_export(folder)
    summary = created.apply_export(s, edits or {})
    backup = s.backup(backup_root())
    before = bytes(s.db.raw)
    s.write()
    if bytes(created.open_export(folder).db.raw) != before:
        raise SaveError(f"The export didn't read back as written. Your backup is in {backup}.")
    return {"ok": True, "backup": backup, **summary}


def _export_delete(self, folder: str) -> dict:
    from . import created
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    root = self.settings.get("save_root", "")
    if not root or not os.path.isdir(root):
        raise SaveError("Set the game save folder in Settings first.")
    return {"ok": True, **created.delete_export(root, folder, backup_root())}


def _export_create(self, body: str, edits: dict) -> dict:
    from . import created
    running = game_running()
    if running:
        raise SaveError(f"Close the game first ({running} is running).")
    root = self.settings.get("save_root", "")
    if not root or not os.path.isdir(root):
        raise SaveError("Set the game save folder in Settings first.")
    return {"ok": True, **created.new_export(root, body, edits or {})}


def _export_slot(self, folder: str, slot: int) -> dict:
    from . import created
    s = self._open_players(folder)
    out = created.export_slot(s, int(slot), os.path.dirname(os.path.normpath(s.folder)))
    return {"ok": True, "folder": out}


State.export_load = _export_load
State.export_apply = _export_apply
State.export_delete = _export_delete
State.export_create = _export_create
State.export_slot = _export_slot


def _head3d(self) -> bytes:
    """The create-a-player head with its face shapes (JSON text), for the looks preview."""
    from . import head3d
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        raise SaveError("Set the game folder in Settings first.")
    try:
        return head3d.cached(romfs, os.path.join(data_dir(), "cache"), self.ps5()).encode()
    except (FileNotFoundError, ValueError) as e:
        raise SaveError(str(e)) from None


State.head3d = _head3d


def _branding(self, body: dict) -> dict:
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        return {"error": "Set your game folder in Settings first."}
    slot, action, value = int(body["index"]), body.get("action"), body.get("value")
    if not (0 <= slot < 30 or (35 <= slot < 125 and action in ("logos", "uniforms", "uniset", "colors"))):
        return {"error": "That's only for Major League teams."}
    running = game_running()
    if running:
        return {"error": f"Close the game first ({running} is running)."}
    out = _branding_do(romfs, slot, action, value)
    if out.get("ok"):
        teams = Rosters(romfs).teams.teams
        other = teams[int(value)].full if action == "uniforms" else ""
        if action == "uniset":
            other = out.get("label", "")
        what = {"logos": f"logos from {value}", "uniforms": f"uniforms swapped with {other}",
                "uniset": f"{other} uniforms" + (" as alternates" if isinstance(value, dict) and value.get("mode") == "add" else ""),
                "colors": "team colours", "rally": f'rally name "{value}"', "calls": "broadcast fixed"}.get(action, action)
        team = teams[slot].full
        league.record(romfs, {"op": "branding", "index": slot, "action": action, "value": value}, f"{team}: {what}")
    return out


def _branding_do(romfs: str, slot: int, action, value) -> dict:
    from . import branding
    if action == "logos":
        done = branding.apply_logos(romfs, slot, str(value))
        return {"ok": True, "message": f"{len(done)} logo images now show the {value.upper()} logo."}
    if action == "uniforms":
        mu, mr = branding.swap_uniforms(romfs, slot, int(value))
        league.flag_uniforms(romfs, remove=[slot, int(value)])
        return {"ok": True, "message": f"Swapped {mu} uniforms and {mr} wear rules."}
    if action == "uniset":
        v = value if isinstance(value, dict) else {}
        r = branding.use_uniform_set(romfs, slot, int(v.get("src", -1)), str(v.get("mode", "")))
        if v.get("mode") == "replace":
            league.flag_uniforms(romfs, remove=[slot])
        how = "are now its home and road" if v.get("mode") == "replace" else "were added as alternates"
        return {"ok": True, "label": r["label"],
                "message": f"{r['added']} {r['label']} uniforms {how}." +
                           (f" Its {r['rules']} special-day wear rules were removed." if r["rules"] else "")}
    if action == "colors":                     # written by league.record, with every other colour change
        from . import teamcolors
        teamcolors.check(value)
        if not teamcolors.colors(romfs):
            return {"error": "The game's colour table (GAMECOLORS) wasn't found or isn't the one League Builder knows."}
        return {"ok": True, "message": "Team colours changed."}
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


def _import_uniform(self, body: dict) -> dict:
    """{index, name, kind, files: {NAME: base64}} for a new upload, or {index, uid, name, kind} when replaying."""
    import base64
    from . import uniimport
    romfs = audio.find_romfs(self.settings.get("game_folder", ""))
    if not romfs:
        return {"error": "Set your game folder in Settings first."}
    running = game_running()
    if running:
        return {"error": f"Close the game first ({running} is running)."}
    slot = int(body["index"])
    if not (0 <= slot < 30 or 35 <= slot < 125):
        return {"error": "Pick an MLB team or a minor-league club."}
    try:
        uid = body.get("uid") or uniimport.save_upload(
            {n: base64.b64decode(d) for n, d in (body.get("files") or {}).items()})
        r = uniimport.install(romfs, slot, uid, str(body.get("name", "")).strip()[:40], str(body.get("kind", "")))
    except ValueError as e:
        return {"error": str(e)}
    team = Rosters(romfs).teams.teams[slot].full
    league.record(romfs, {"op": "uniimport", "index": slot, "uid": uid, "name": r["name"], "kind": body.get("kind")},
                  f"{team}: imported uniform \"{r['name']}\" ({r['kind'].lower()})")
    return {"ok": True, **r}


State.import_uniform = _import_uniform


LEVEL_ORDER = ["MLB", "Triple-A", "Double-A", "High-A", "Negro Leagues", "College", "World Baseball Classic",
               "High school", "Other"]
# Logos with no team row in the roster file, named by hand. Negro Leagues codes not listed are shown by code.
NAMES = {
    "ngl": {"ant": "Kansas City All Nations", "bbs": "Baltimore Black Sox", "nwt": "NW (unknown)", "pbc": "C (unknown)",
            "gen": "MLB logo",
            "bal": "Baltimore Elite Giants", "bbb": "Birmingham Black Barons", "cag": "Chicago American Giants",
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


HIDDEN_LOGOS: set[tuple[str, str]] = set()


def branding_info(romfs: str, teams) -> dict:
    """What the relocation tools need: logo sources (named, in level order), uniforms, rally names, stock copies."""
    from . import branding, farm, gamefiles, teamcolors
    from . import commentary as C
    rows = {"aaa": range(35, 65), "aa": range(65, 95), "a": range(95, 125), "uni": range(135, 154),
            "hs": range(131, 135), "": list(range(32, 35)) + list(range(125, 129))}
    out = {"logo_sources": [], "uniforms": {}, "rally": [], "changed_files": len(gamefiles.changed_files(romfs)),
           "changed_list": ["/".join(r) for r in gamefiles.changed_files(romfs)]}
    try:
        srcs = []
        for src in branding.logo_sources(romfs):
            fam, code = src["family"], src["code"]
            if (fam, code) in HIDDEN_LOGOS:
                continue
            level = src["level"]
            if fam == "" and code in branding.MLB_CODES:
                cities, nicks = C.MLB[branding.MLB_CODES.index(code)]
                label = f"{cities[0]} {nicks[0]}"
            else:
                if fam == "":
                    level = "Other"
                label = NAMES.get(fam, {}).get(code)
                if not label and fam in farm.RANGES:      # the logo belongs to a slot; name the club there now
                    slot = next((i for i in farm.RANGES[fam] if farm.CODES[i] == code), None)
                    label = teams[slot].full if slot is not None and slot < len(teams) else None
                if not label and fam in rows:
                    t = next((t for t in teams if t.index in rows[fam] and t.short.strip().lower() == code), None)
                    label = t.full if t else None
                label = label or code.upper()
            srcs.append(src | {"label": label, "level": level})
        srcs.sort(key=lambda s: (LEVEL_ORDER.index(s["level"]) if s["level"] in LEVEL_ORDER else 99, s["label"]))
        out["logo_sources"] = srcs
        out["uniforms"] = {k: v for k, v in branding.uniform_sets(romfs).items() if k in branding.FRANCHISE_SLOTS}
        out["uniform_sources"] = branding.uniform_set_sources(romfs)
        out["rally"] = branding.rally_names(romfs)
        out["colors"] = teamcolors.colors(romfs)
    except (OSError, ValueError) as e:
        out["error"] = str(e)
    return out


FONT_TYPES = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}


def make_handler(state: State, presence: "Presence | None" = None):
    presence = presence or Presence()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass                # the page moved on before the reply arrived (e.g. a logo it no longer shows)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def _local(self):
            # Refuse requests from other sites in the browser (only this page may call the API).
            origin = self.headers.get("Origin")
            return self._host_ok() and origin in (None, f"http://{HOST}:{PORT}", f"http://localhost:{PORT}")

        def _host_ok(self):
            # Only answer requests addressed to this PC by name (blocks DNS-rebinding tricks).
            return self.headers.get("Host") in (f"{HOST}:{PORT}", f"localhost:{PORT}")

        def do_GET(self):
            self._counted(self._get)

        def do_POST(self):
            self._counted(self._post)

        def _counted(self, answer):
            presence.start(self.path if self._host_ok() else "/api/bye")
            try:
                answer()
            finally:
                presence.end()

        def _get(self):
            if not self._host_ok():
                return self._send(403, {"error": "forbidden"})
            if self.path == "/api/about":
                return self._send(200, {"version": __version__})
            if self.path in ("/", "/index.html"):
                with open(UI, "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            artwork = ARTWORK.get(self.path.split("?")[0])
            if artwork:
                path = asset_file(artwork)
                if not path:
                    return self._send(404, b"", "image/png")
                with open(path, "rb") as f:
                    return self._send(200, f.read(), ICON_TYPES[os.path.splitext(path)[1]])
            if self.path == "/font/team":
                path = state.settings.get("team_font") or os.path.join(os.path.dirname(UI), "fonts", "Anton-Regular.ttf")
                ext = os.path.splitext(path)[1].lower()
                if ext not in FONT_TYPES or not os.path.isfile(path):
                    path, ext = os.path.join(os.path.dirname(UI), "fonts", "Anton-Regular.ttf"), ".ttf"
                with open(path, "rb") as f:
                    return self._send(200, f.read(), FONT_TYPES[ext])
            if self.path.startswith("/logo/"):
                from urllib.parse import parse_qs, urlparse
                from . import logoview
                u = urlparse(self.path)
                key = u.path[len("/logo/"):].removesuffix(".png")
                if key.startswith("slot/"):
                    key = logoview.key_for_slot(int(key[5:])) if key[5:].isdigit() else None
                romfs = audio.find_romfs(state.settings.get("game_folder", ""))
                try:
                    if not key or not romfs:
                        raise KeyError(key)
                    size = int(parse_qs(u.query).get("s", ["96"])[0])
                    return self._send(200, logoview.png(romfs, key, size), "image/png")
                except Exception:             # a missing logo is never worth an error
                    return self._send(404, b"", "image/png")
            if self.path == "/api/status":
                notes, state.notices[:] = list(state.notices), []
                return self._send(200, {"game_running": game_running(), "notices": notes, "watch": state.watch})
            if self.path == "/api/backup-usage":
                from . import gamefiles
                try:
                    return self._send(200, gamefiles.usage())
                except OSError as e:
                    return self._send(200, {"error": str(e)})
            if self.path == "/api/state":
                with state.lock:
                    return self._send(200, state.snapshot())
            self._send(404, {"error": "not found"})

        def _post(self):
            if not self._local():
                return self._send(403, {"error": "forbidden"})
            if self.path == "/api/bye":                    # the page was closed (or is being reloaded)
                presence.bye()
                return self._send(200, {"ok": True})
            if self.path == "/api/stop":                   # a newer League Builder wants to start
                presence.asked = time.monotonic()
                return self._send(200, {"ok": True})
            from . import gamefiles
            try:
                body = self._body()
                with state.lock, gamefiles.action():
                    if self.path == "/api/clear-backups":
                        return self._send(200, {"ok": True, **gamefiles.clear_backups()})
                    if self.path == "/api/open-backups":
                        folder = backup_root()
                        os.makedirs(folder, exist_ok=True)
                        if os.name != "nt":
                            return self._send(200, {"error": f"Your backups are in {folder}"})
                        os.startfile(folder)
                        return self._send(200, {"ok": True})
                    if self.path == "/api/settings":
                        if "backup_folder" in body:              # first: a folder that won't do saves nothing
                            clean = lambda k: str(body.get(k, state.settings.get(k)) or "").strip().strip('"')
                            state.settings["backup_folder"] = check_backup_folder(
                                str(body["backup_folder"] or ""), [clean("game_folder"), clean("save_root")])
                        if "save_root" in body:
                            root = str(body["save_root"]).strip().strip('"')
                            root = save_root(root) if root else ""
                            if root != state.settings.get("save_root"):
                                _set_save_root(state, root)
                        if "auto_parks" in body:
                            state.settings["auto_parks"] = bool(body["auto_parks"])
                        if "franchise" in body:
                            state.settings["franchise"] = str(body["franchise"] or "")
                        if body.get("theme") in ("dark", "light", "cb"):
                            state.settings["theme"] = body["theme"]
                        old_game = state.settings.get("game_folder", "")
                        for k in ("game_folder", "game_exe", "team_font"):
                            if k in body:
                                state.settings[k] = str(body[k]).strip().strip('"')
                        _follow_game_folder(state, old_game)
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
                    if self.path in PACK_FIRST:            # the High-A uniform pack goes in before the first change
                        r = state.ensure_pack()
                        if r.get("error"):
                            return self._send(200, r)
                    if self.path == "/api/branding":
                        return self._send(200, state.branding(body))
                    if self.path == "/api/restore":
                        return self._send(200, state.restore_all())
                    if self.path == "/api/adopt-stock":
                        from . import gamefiles
                        romfs = audio.find_romfs(state.settings.get("game_folder", ""))
                        if not romfs:
                            return self._send(200, {"error": "Set your game folder in Settings first."})
                        files = gamefiles.adopt_as_stock(romfs)
                        league.mark_current(romfs)          # the recorded league is kept
                        return self._send(200, {"ok": True, "files": files})
                    if self.path == "/api/league/export":
                        romfs = audio.find_romfs(state.settings.get("game_folder", ""))
                        if not romfs:
                            return self._send(200, {"error": "Set your game folder in Settings first."})
                        name = str(body.get("name", ""))
                        league.rename(romfs, name)
                        return self._send(200, {"ok": True, "league": league.export(romfs, name, __version__)})
                    if self.path == "/api/league/remove":
                        return self._send(200, state.remove_step(int(body["index"])))
                    if self.path == "/api/league/rebuild":
                        return self._send(200, state.rebuild_league())
                    if self.path == "/api/league/import":
                        return self._send(200, state.import_league(body.get("league")))
                    if self.path == "/api/apply-parks":
                        return self._send(200, state.apply_parks(str(body.get("save_folder", "")).strip().strip('"')))
                    if self.path == "/api/clubswap":
                        return self._send(200, state.club_swap(int(body["mlb"]), int(body["club"])))
                    if self.path == "/api/uniimport":
                        return self._send(200, state.import_uniform(body))
                    if self.path == "/api/franchise/list":
                        return self._send(200, state.franchises())
                    if self.path == "/api/franchise/update":
                        return self._send(200, state.franchise_update(str(body.get("folder", "")), bool(body.get("apply"))))
                    if self.path == "/api/head3d":
                        return self._send(200, state.head3d())
                    if self.path == "/api/players/export/load":
                        return self._send(200, state.export_load(str(body.get("folder", ""))))
                    if self.path == "/api/players/export/apply":
                        return self._send(200, state.export_apply(str(body.get("folder", "")), body.get("edits") or {}))
                    if self.path == "/api/players/export/delete":
                        return self._send(200, state.export_delete(str(body.get("folder", ""))))
                    if self.path == "/api/players/export/create":
                        return self._send(200, state.export_create(str(body.get("body", "")), body.get("edits") or {}))
                    if self.path == "/api/players/export/new":
                        return self._send(200, state.export_slot(str(body.get("folder", "")), body.get("slot", 0)))
                    if self.path == "/api/players/list":
                        return self._send(200, state.players_list())
                    if self.path == "/api/players/load":
                        return self._send(200, state.players_load(str(body.get("folder", ""))))
                    if self.path == "/api/players/apply":
                        return self._send(200, state.players_apply(str(body.get("folder", "")), body.get("plan") or {}))
                    if self.path == "/api/coaches/load":
                        return self._send(200, state.coaches_load(str(body.get("folder", ""))))
                    if self.path == "/api/coaches/apply":
                        return self._send(200, state.coaches_apply(str(body.get("folder", "")), body.get("plan") or {}))
                    if self.path == "/api/franchise/realign":
                        return self._send(200, state.franchise_realign(str(body.get("folder", "")), int(body["a"]), int(body["b"])))
                    if self.path == "/api/realign":
                        if not body.get("confirmed"):
                            under_way = state.under_way()
                            if under_way:
                                return self._send(200, {"under_way": under_way})
                        return self._send(200, state.realign(int(body["a"]), int(body["b"])))
                    if self.path == "/api/pack":
                        return self._send(200, state.set_pack(bool(body.get("on"))))
                    if self.path == "/api/levelswap":
                        return self._send(200, state.level_swap(int(body["a"]), int(body["b"])))
                    if self.path == "/api/farm":
                        return self._send(200, state.farm(body.get("wanted", {})))
                    if self.path == "/api/teams":
                        return self._send(200, state.edit_teams(body.get("edits", {})))
                    if self.path == "/api/team":
                        return self._send(200, state.edit_team(int(body["index"]), body.get("changes", {})))
            except (OSError, SaveError, ValueError, KeyError, RuntimeError, TypeError) as e:
                return self._send(200, {"error": str(e)})
            self._send(404, {"error": "not found"})

    return Handler


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"      # on Windows that would let a second copy share the port


class Presence:
    """Whether anyone still uses the app. It runs without a window, so it stops by itself after its page is closed."""
    WAIT = 90                                  # seconds; a page in a background tab may only call once a minute

    def __init__(self):
        self.lock = threading.Lock()
        self.busy = 0
        self.left = None                       # when the page was closed; None while one is open (or none was opened yet)
        self.asked = None                      # when another version of the app asked this one to stop

    def start(self, path: str) -> None:
        with self.lock:
            self.busy += 1
            if path not in ("/api/bye", "/api/about", "/api/stop"):
                self.left = None

    def end(self) -> None:
        with self.lock:
            self.busy -= 1

    def bye(self) -> None:
        self.left = time.monotonic()

    def over(self) -> bool:
        now = time.monotonic()
        with self.lock:
            return not self.busy and ((self.asked is not None and now - self.asked < 20)
                                      or (self.left is not None and now - self.left > self.WAIT))


def _stop_loop(server, state, presence: Presence, every: float = 2) -> None:
    """Stop once nobody uses the app and the game is closed, after a last look for a new franchise to put home parks in."""
    while True:
        time.sleep(every)
        if not presence.over() or game_running():
            continue
        with state.lock:                       # also waits for a change that is still being made
            try:
                state.watch_once()
            except Exception:
                pass
            if presence.over() and not game_running():
                return server.shutdown()


def _tell(text: str) -> None:
    """Say something that has to be seen, also when there is no window to print it in."""
    print(text)
    if os.name == "nt" and getattr(sys, "_lb_hidden", False):
        import ctypes
        from . import APP_NAME
        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x40)


APP_WINDOWS = ("chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe")      # browsers that can show a page in a plain window


def _window_browser() -> str | None:
    """The default browser if it can show a page without tabs and address bar, else Edge. None: neither is there."""
    if os.name != "nt":
        return None
    import winreg

    def value(root, key, name=""):
        try:
            with winreg.OpenKey(root, key) as k:
                return str(winreg.QueryValueEx(k, name)[0])
        except OSError:
            return ""
    kind = value(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId")
    command = value(winreg.HKEY_CLASSES_ROOT, rf"{kind}\shell\open\command") if kind else ""
    default = command.split('"')[1] if command.count('"') >= 2 else command.split(" ")[0]
    edge = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
    for exe in (default, value(winreg.HKEY_CURRENT_USER, edge), value(winreg.HKEY_LOCAL_MACHINE, edge)):
        exe = exe.strip('"')
        if os.path.basename(exe).lower() in APP_WINDOWS and os.path.isfile(exe):
            return exe
    return None


def open_page(url: str) -> None:
    """Show the app in a window of its own, or as a normal page if no installed browser can do that."""
    try:
        exe = _window_browser()
        if exe:
            subprocess.Popen([exe, f"--app={url}", "--window-size=1500,1000"], close_fds=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    except OSError as e:
        print(f"Couldn't open a window ({e}); using the browser.")
    webbrowser.open(url)


def _call(path: str, data: bytes | None = None) -> dict | None:
    """Ask a League Builder that is already running. None if nothing answers, {} if it doesn't know the question."""
    from urllib.error import HTTPError
    from urllib.request import ProxyHandler, build_opener
    try:
        with build_opener(ProxyHandler({})).open(f"http://{HOST}:{PORT}{path}", data, timeout=5) as r:
            return json.loads(r.read())
    except HTTPError:
        return {}
    except (OSError, ValueError):
        return None


def _make_room() -> bool:
    """The port is taken. False: this very version runs already. True: another version did, and has stopped now."""
    other = _call("/api/about")
    if other is None:
        raise OSError(f"Another program on this PC is using port {PORT}, which League Builder needs.")
    if other.get("version") == __version__:
        return False
    if other.get("version"):
        _call("/api/stop", b"{}")
        for _ in range(40):
            if _call("/api/about") is None:
                return True
            time.sleep(0.5)
    raise OSError("Another version of League Builder is still running. Close its window or page and the game, wait two minutes, then start this one again.")


def run(open_browser: bool = True) -> None:
    from . import APP_NAME
    if sys.stdout is None or sys.stderr is None:           # started without a window: keep messages in a file
        sys._lb_hidden = True
        try:
            sys.stdout = sys.stderr = open(os.path.join(data_dir(), "log.txt"), "w", encoding="utf-8", buffering=1)
        except OSError:                                    # another copy has it open
            sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        _run(open_browser)
    except Exception as e:
        import traceback
        traceback.print_exc()
        _tell(f"{APP_NAME} couldn't start.\n\n{e}")
        raise SystemExit(1) from None


def _run(open_browser: bool) -> None:
    from . import APP_NAME
    url = f"http://{HOST}:{PORT}/"
    state, presence = State(), Presence()
    try:
        server = Server((HOST, PORT), make_handler(state, presence))
    except OSError:
        if not _make_room():
            print(f"{APP_NAME} is already running at {url}; opening it.")
            if open_browser:
                open_page(url)
            return
        server = Server((HOST, PORT), make_handler(state, presence))
    for loop, args in ((_watch_loop, (state,)), (_stop_loop, (server, state, presence))):
        threading.Thread(target=loop, args=args, daemon=True).start()
    print(f"{APP_NAME} {__version__} running at {url}")
    print("It stops by itself a minute or two after you close it (once the game is closed, too).")
    if open_browser:
        threading.Timer(0.5, open_page, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run("--no-browser" not in sys.argv)
