"""League files: one small file that rebuilds a whole league setup on any install.

Every change made in the app (team edits, logos, uniforms, rally names, broadcast fixes, realignment, farm
systems) is recorded as a step in a journal (league.json in the app's data folder). Exporting writes the journal
to a .league file (.showleague before 1.0); importing puts the install back to stock and replays the steps in order, so the result is
the same on every install. The file holds names and choices only, no game data, so it can be shared.

Each game install (romfs folder) has its own journal, since each install is its own league.
The journal is "complete" when it started from stock files: after a restore to stock, or when nothing had been
changed before the first step. Changes made before the journal existed (app 0.5 and earlier) aren't in it.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from .builds import at
from .paths import data_dir

FORMAT = 1
EXT = ".league"
OLD_EXTS = (".showleague",)


def _path(romfs: str) -> str:
    key = hashlib.sha1(os.path.normcase(os.path.abspath(romfs)).encode("utf-8")).hexdigest()[:12]
    folder = os.path.join(data_dir(), "leagues")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{key}.json")


def load(romfs: str) -> dict:
    try:
        with open(_path(romfs), encoding="utf-8") as f:
            j = json.load(f)
        if isinstance(j.get("steps"), list):
            return j
    except (OSError, ValueError):
        pass
    return {"name": "", "game_folder": romfs, "steps": [], "complete": _is_stock(romfs)}


def _is_stock(romfs: str) -> bool:
    """Whether every file this app has a stock copy of is still stock in this install."""
    from . import gamefiles
    return not gamefiles.changed_files(romfs)


def ensure(romfs: str) -> None:
    """Start the journal before anything is changed, so a fresh install's is complete."""
    if not os.path.exists(_path(romfs)):
        _store(romfs, load(romfs))


def _store(romfs: str, j: dict) -> None:
    path = _path(romfs)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(j, f, indent=2)
    os.replace(path + ".tmp", path)


def _file_states(romfs: str) -> dict[str, list[int]]:
    """Size and modified time of every game file this app has ever changed, as they are in this install now."""
    from . import gamefiles
    out = {}
    for rel in gamefiles.stock_files(romfs):
        try:
            st = os.stat(at(romfs, *rel))
        except OSError:
            continue
        out["/".join(rel)] = [st.st_size, st.st_mtime_ns]
    return out


STRUCTURAL = ("realign", "farm", "clubswap", "levelswap")              # steps that move teams between slots


def _structural(step: dict) -> bool:
    return step.get("op") in STRUCTURAL or (step.get("op") == "branding" and step.get("action") == "uniforms")


def compact(steps: list[dict]) -> list[dict]:
    """The same league with fewer steps: an identical logo change made again, or a team field or rally name set
    again, replaces the earlier one. Only within a stretch with no realign, farm move or uniform swap in between,
    since those change which team is in which slot."""
    out: list[dict] = []
    start = 0                                  # first step after the last structural one
    for step in steps:
        step = dict(step)
        op = step.get("op")
        if _structural(step):
            out.append(step)
            start = len(out)
            continue
        if op == "teams":
            edits = {k: dict(v) for k, v in step.get("edits", {}).items()}
            for earlier in out[start:]:
                if earlier.get("op") != "teams":
                    continue
                for slot, fields in edits.items():
                    old = earlier["edits"].get(slot)
                    if not old:
                        continue
                    for f in fields:
                        if f in old:
                            del old[f]
                            earlier["label"] = earlier.get("label", "").split(" (")[0] + " (partly changed later)"
                    if not old:
                        del earlier["edits"][slot]
            out = out[:start] + [x for x in out[start:] if x.get("op") != "teams" or x["edits"]]
            step["edits"] = edits
            out.append(step)
            continue
        if op == "branding":
            act, idx = step.get("action"), step.get("index")
            region = out[start:]
            if act == "logos" and any(x.get("op") == "branding" and x.get("action") == "logos" and x.get("index") == idx
                                      and x.get("value") == step.get("value") for x in region):
                continue                       # the same logos again: nothing changes
            if act == "rally":
                out = out[:start] + [x for x in region if not (x.get("op") == "branding" and x.get("action") == "rally"
                                                                and x.get("index") == idx)]
            if act == "colors":                # one step with the latest of each pair
                same = lambda x: x.get("op") == "branding" and x.get("action") == "colors" and x.get("index") == idx
                step["value"] = {k: v for x in [*filter(same, region), step] for k, v in x["value"].items()}
                out = out[:start] + [x for x in region if not same(x)]
        out.append(step)
    return out


def record(romfs: str, step: dict, label: str) -> None:
    j = load(romfs)
    before = j["steps"]
    if step.get("op") in STRUCTURAL or step.get("action") == "colors":
        from . import teamcolors
        try:
            teamcolors.update(romfs, before, step)
        except Exception:                      # never let the colours stop a team from moving
            if step.get("action") == "colors":
                raise
    j["steps"] = compact(before + [step | {"label": label}])
    if step.get("op") in STRUCTURAL:               # state icons follow where the teams are now
        from . import stateicons
        try:
            stateicons.update(romfs, j["steps"])
        except Exception:                      # never let the icons stop a league change
            pass
    try:                                       # placeholder logos (High-A clubs in LOGO1/4/5) get the teams' own
        from . import logofill
        logofill.run(romfs)
    except Exception:                          # never let the logos stop a league change
        pass
    j["files"] = _file_states(romfs)          # what the game files look like after our change
    _store(romfs, j)


def without(romfs: str, index: int) -> list[dict]:
    """The recorded steps with one removed (for rebuilding without it)."""
    steps = load(romfs)["steps"]
    if not 0 <= index < len(steps):
        raise ValueError("That change isn't in the list any more.")
    return compact(steps[:index] + steps[index + 1:])


def outside_changes(romfs: str) -> list[str]:
    """Game files changed by something else (e.g. Mod the Show Manager's Apply) since this app last changed them."""
    j = load(romfs)
    if not j["steps"]:
        return []
    if j.get("unfinished"):                    # our own rebuild stopped part-way: not another tool's change
        return ["(the last rebuild stopped part-way: rebuild again)"]
    if "files" not in j:                       # recorded before 0.9.1: check whether the changes are visibly missing
        return _missing(romfs, j["steps"])
    now = _file_states(romfs)
    return sorted(f for f, st in j["files"].items() if now.get(f) != st)


# a file each kind of change always writes; if it's still stock, that change isn't in place
EXPECTS = {"teams": "FRONTEND/STATS/ROSTERS.BIN", "realign": "FRONTEND/STATS/ROSTERS.BIN",
           "farm": "FRONTEND/STATS/ROSTERS.BIN", "logos": "NSW/UI/ART/TEXTURES/LOGO2.TEX",
           "uniforms": "FRONTEND/UNIFORMS/MLBUNIS.JSON", "rally": "NSW/UI/DISPLAYTEXT/COMMON.NSW_EN", "colors": "NSW/UI/GAMECOLORS.NSW"}


def _missing(romfs: str, steps: list[dict]) -> list[str]:
    from . import gamefiles
    changed = {"/".join(r) for r in gamefiles.changed_files(romfs)}
    stock = {"/".join(r) for r in gamefiles.stock_files(romfs)}
    want = {EXPECTS.get(s.get("action") if s.get("op") == "branding" else s.get("op")) for s in steps}
    return sorted(f for f in want if f and f in stock and f not in changed)


def mark_current(romfs: str) -> None:
    """Accept the files as they are now (after a rebuild or a restore)."""
    j = load(romfs)
    j["files"] = _file_states(romfs)
    j.pop("unfinished", None)
    _store(romfs, j)


def reset(romfs: str, name: str = "") -> None:
    """After the game files are back to stock: an empty, complete journal. The journal it replaces is kept
    (leagues/<key>-<time>.json), so a rebuild that fails part-way never loses the league."""
    old = load(romfs)
    if old.get("steps"):
        import time
        keep = _path(romfs)[:-5] + "-" + time.strftime("%Y%m%d-%H%M%S") + ".json"
        with open(keep, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2)
    _store(romfs, {"name": name, "game_folder": romfs, "steps": [], "complete": True})


def is_unfinished(romfs: str) -> bool:
    return bool(load(romfs).get("unfinished"))


def keep_unfinished(romfs: str, steps: list[dict], name: str) -> None:
    """A rebuild or load stopped part-way: record the whole league again (the files are only partly there, so the
    app shows the files as changed and offers Rebuild league once the problem is fixed)."""
    j = load(romfs)
    j.update({"name": name, "steps": steps, "unfinished": True, "files": _file_states(romfs)})
    _store(romfs, j)


def kept_versions(romfs: str) -> list[str]:
    """Journals kept by reset(), newest first."""
    base = os.path.basename(_path(romfs))[:-5]
    folder = os.path.dirname(_path(romfs))
    return sorted((os.path.join(folder, f) for f in os.listdir(folder) if f.startswith(base + "-")), reverse=True)


def borrowed(romfs: str) -> list[int]:
    """Slots wearing uniforms they were left with (a club with none of its own moved there), until a choice is made."""
    return sorted(load(romfs).get("borrowed", []))


def flag_uniforms(romfs: str, add=(), remove=(), perm: dict[int, int] | None = None) -> None:
    """Update the borrowed-uniform marks: perm (new slot -> old slot) moves them with teams, then add/remove."""
    j = load(romfs)
    marks = set(j.get("borrowed", []))
    if perm:
        to = {s: t for t, s in perm.items()}
        marks = {to.get(m, m) for m in marks}
    marks |= set(add)
    marks -= set(remove)
    j["borrowed"] = sorted(marks)
    _store(romfs, j)


def rename(romfs: str, name: str) -> None:
    j = load(romfs)
    j["name"] = name.strip()
    _store(romfs, j)


def export(romfs: str, name: str, app_version: str) -> dict:
    j = load(romfs)
    return {"format": FORMAT, "name": name.strip() or j.get("name") or "My league", "app": app_version,
            "game": "MLB The Show 26 (Switch 1.0.20, PC port)", "exported": time.strftime("%Y-%m-%d"),
            "complete": j.get("complete", False), "steps": compact(j["steps"])}


OPS = ("pack", "teams", "branding", "realign", "farm", "clubswap", "levelswap")


def check(preset: dict) -> list[dict]:
    """The steps of a league file, or ValueError if it isn't one."""
    if not isinstance(preset, dict) or preset.get("format") != FORMAT or not isinstance(preset.get("steps"), list):
        raise ValueError("That isn't a league file from this app.")
    for i, s in enumerate(preset["steps"], 1):
        if not isinstance(s, dict) or s.get("op") not in OPS:
            raise ValueError(f"Step {i} of the league file isn't one this version knows.")
    return preset["steps"]
