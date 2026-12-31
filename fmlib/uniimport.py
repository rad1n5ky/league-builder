"""Import a uniform made elsewhere (Mod the Show Manager, or any finished .TEX set) for a team or club.

The three files (UNIFORM.TEX, CAPHELMET.TEX, PANTS.TEX) are kept in the data folder under an id made from their
contents, so a rebuild can install them again. Installing copies them to romfs/NSW/UNIFORMS/LB/<ID>/<ASSET> and
adds a uniform entry for the team, with the team's own home or road entry as the template.

The PS5 version has two folders for each uniform: it takes the jersey and pants from PS5/UNIFORMS25 (another jersey layout, with
the lettering in a texture of its own) and only the cap from PS5/UNIFORMS. Both are filled; what the game doesn't draw from
UNIFORMS is the template's.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil

from .builds import PS5_ART, at, is_ps5
from . import gamefiles
from . import uniforms as U
from .logos import Pack
from .paths import data_dir

UNI_DIR = ("NSW", "UNIFORMS")
UNI25_DIR = ("NSW", "UNIFORMS25")            # PS5 version only: the jersey and pants the game draws
FILES = ("UNIFORM.TEX", "CAPHELMET.TEX", "PANTS.TEX")
# kind -> (unitype, home_away); home and road become the team's own (its old ones stay as alternates)
KINDS = {"home": (0, 1), "away": (0, 0), "alth": (1, 1), "alta": (1, 0), "bp": (6, 1)}
LABELS = {"home": "Home", "away": "Road", "alth": "Alternate", "alta": "Road alternate", "bp": "Batting practice"}


def store() -> str:
    return os.path.join(data_dir(), "uniform-imports")


def save_upload(files: dict[str, bytes]) -> str:
    """Keep an uploaded set; returns its id. Every file must be one of the three and a readable texture pack."""
    got = {name.upper(): data for name, data in files.items()}
    unknown = set(got) - set(FILES)
    if unknown:
        raise ValueError(f"Not a uniform file: {', '.join(sorted(unknown))}. Expected {', '.join(FILES)}.")
    if "UNIFORM.TEX" not in got:
        raise ValueError("UNIFORM.TEX is missing; a uniform needs at least that (and usually CAPHELMET.TEX and PANTS.TEX).")
    h = hashlib.sha1()
    for name in FILES:
        h.update(name.encode() + b"\0" + got.get(name, b""))
    uid = h.hexdigest()[:10]
    folder = os.path.join(store(), uid)
    os.makedirs(folder, exist_ok=True)
    for name, data in got.items():
        path = os.path.join(folder, name)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        try:
            Pack(path + ".tmp")
        except Exception as e:
            os.remove(path + ".tmp")
            raise ValueError(f"{name} isn't a texture pack the game can read ({e}).") from None
        os.replace(path + ".tmp", path)
    return uid


def is_ps5_set(uid: str) -> bool:
    """Whether an imported uniform's files are the PS5 version's kind."""
    path = os.path.join(store(), uid, "UNIFORM.TEX")
    return os.path.isfile(path) and Pack(path).ps5


def _sources(romfs: str, src: str, template: dict) -> list[tuple[tuple[str, ...], str]]:
    """[(folder and file under the uniform's own path, file to copy)]: the imported files, and the template's for the rest."""
    own = (*template["uniform_path"].split("/"), template["assetname"].upper())
    mine = lambda f: os.path.join(src, f)
    if not is_ps5(romfs):
        return [((UNI_DIR, f), mine(f) if os.path.isfile(mine(f)) else at(romfs, *UNI_DIR, *own, f)) for f in FILES]
    out = [((UNI25_DIR, f), mine(f) if os.path.isfile(mine(f)) else at(romfs, *UNI25_DIR, *own, f)) for f in ("UNIFORM.TEX", "PANTS.TEX")]
    for f in (*FILES, "DECALS.TEX"):
        out.append(((UNI_DIR, f), mine(f) if f == "CAPHELMET.TEX" and os.path.isfile(mine(f)) else at(romfs, *UNI_DIR, *own, f)))
    return out


def install(romfs: str, slot: int, uid: str, name: str, kind: str) -> dict:
    if kind not in KINDS:
        raise ValueError("Choose home, road, alternate, road alternate or batting practice.")
    src = os.path.join(store(), uid)
    if not os.path.isfile(os.path.join(src, "UNIFORM.TEX")):
        raise ValueError("The imported uniform's files aren't on this computer any more (import them again).")
    if is_ps5_set(uid) != is_ps5(romfs):
        raise ValueError(PS5_ART if is_ps5(romfs) else "That uniform was made for the PS5 version of the game; this is the Switch version.")
    if is_ps5(romfs) and "chestdecal-color" not in Pack(os.path.join(src, "UNIFORM.TEX")).entries:
        raise ValueError("That UNIFORM.TEX is from PS5/UNIFORMS, which the game doesn't draw jerseys from. Pick UNIFORM.TEX and "
                         "PANTS.TEX from the uniform's folder in PS5/UNIFORMS25, and CAPHELMET.TEX from PS5/UNIFORMS.")
    up, _ = U.paths(romfs)
    unis = U.load(up)
    own = U.owned(unis, slot)
    unitype, home_away = KINDS[kind]
    template = next((u for u in own if u.get("unitype") == 0 and u.get("home_away") == home_away), None) or \
        next((u for u in own if u.get("unitype") == 0), None)
    if not template:
        raise ValueError("This team has no uniforms of its own to base the new one on (swap some in first).")
    folder_id = uid.upper()
    asset = f"x{uid[:4]}{kind}"          # short, like the game's own (alth, tb3altA1)
    have = {f for f in FILES if os.path.isfile(os.path.join(src, f))}
    files = [((*d, "LB", folder_id, asset.upper(), f), path) for (d, f), path in _sources(romfs, src, template) if os.path.isfile(path)]
    gamefiles.backup(romfs, [U.UNIS])
    if is_ps5(romfs):
        gamefiles.open_for(romfs, [rel for rel, _ in files])
    for rel, path in files:
        dst = at(romfs, *rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        gamefiles.put(path, dst)
    added = [rel for rel, _ in files]
    gamefiles.record_added(romfs, added)
    if unitype == 0:                      # the new one is the team's home (or road); the old one stays as an alternate
        for u in own:
            if u.get("unitype") == 0 and u.get("home_away") == home_away:
                u["unitype"] = 1
                u["dpy_name"] = f"Old {u.get('dpy_name', '')}".strip()
    e = dict(template)
    e.update({"id": max(int(u["id"]) for u in unis["uniforms"]) + 1, "assetname": asset,
              "uniform_path": f"LB/{folder_id}", "unitype": unitype, "home_away": home_away,
              "dpy_name": name or LABELS[kind], "hideInFE": 0})
    unis["uniforms"].append(e)
    if "count" in unis:
        unis["count"] = len(unis["uniforms"])
    U.dump(unis, up)
    with open(os.path.join(src, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"name": name, "kind": kind}, f)
    return {"name": e["dpy_name"], "kind": LABELS[kind], "files": sorted(have)}
