"""High-A uniform pack: uniforms for the 30 High-A clubs, which the game ships without.

The game only simulates High-A games, so none of its High-A clubs has a uniform; one moved up a level or to
the majors has nothing to wear. The pack gives each High-A slot a home and a road uniform:

- entries in FRONTEND/UNIFORMS/MLBUNIS.JSON (gameid = the club's slot, uniform_path "A/<CODE>", new ids), and
- texture folders NSW/UNIFORMS/A/<CODE>/HOME and AWAY (CAPHELMET.TEX, PANTS.TEX, UNIFORM.TEX), started as a
  copy of the parent organisation's Double-A club's uniforms, for your own art to replace (e.g. made in Mod the
  Show Manager, which writes to the same folders).

Clubs with finished art in fmlib/data/singlea/<CODE>/ get it applied to the copied textures (unipatch), and any
extra uniforms listed in its uniforms.json (an alternate: entry and folder started from the home set).

The pack is installed on the stock league, before any other change, so it moves with clubs like any uniform.
"""
from __future__ import annotations

import json
import os
import shutil

from . import farm, gamefiles, unipatch
from .logos import Pack
from . import uniforms as U

UNI_DIR = ("NSW", "UNIFORMS")
ASSETS = (("home", "HOME"), ("away", "AWAY"))
FILES = ("CAPHELMET.TEX", "PANTS.TEX", "UNIFORM.TEX")
SLOTS = range(95, 125)
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "singlea")


def art(code: str) -> dict:
    """The club's shipped art: {"folders", "extra" (more uniforms), "base" (home/away entry settings)}."""
    root = os.path.join(DATA, code)
    if not os.path.isdir(root):
        return {"folders": [], "extra": [], "base": {}}
    j = {}
    try:
        with open(os.path.join(root, "uniforms.json"), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        pass
    return {"folders": sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))),
            "extra": j.get("extra", []), "base": j.get("base", {})}     # base: settings for the home/away entries


def _patch(dst: str, code: str, folder: str) -> bool:
    """Shipped art onto a freshly copied file: a plain cap surface (the parent's cap logo is embroidered into the
    copied one), then the club's finished uniform if there is one. True if the club's art was applied."""
    name = os.path.basename(dst).replace(".TEX", ".unipatch")
    shared = os.path.join(DATA, "_shared", name)
    p = os.path.join(DATA, code, folder, name)
    todo = [x for x in (shared, p) if os.path.isfile(x)]
    if not todo:
        return False
    pack = Pack(dst)
    for x in todo:
        with open(x, "rb") as f:
            unipatch.apply(pack, f.read())
    pack.save()
    return os.path.isfile(p)


def _names(romfs: str) -> dict[int, str]:
    from .rosters import Rosters
    teams = Rosters(romfs).teams.teams
    return {s: teams[s].full for s in SLOTS}


def pack_slots(romfs: str) -> list[int]:
    """Slots wearing pack uniforms now."""
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return []
    return sorted({int(u["gameid"]) for u in U.load(up)["uniforms"] if str(u.get("uniform_path", "")).startswith("A/")})


def installed(romfs: str) -> bool:
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return False
    return any(str(u.get("uniform_path", "")).startswith("A/") for u in U.load(up)["uniforms"])


def available(romfs: str) -> bool:
    """Whether the pack can go in: the Double-A uniforms it starts from are there."""
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return False
    unis = U.load(up)
    for p in range(30):
        for u in U.owned(unis, farm.AFFILIATES["aa"][p]):
            src = os.path.join(romfs, *UNI_DIR, *str(u.get("uniform_path", "")).split("/"), str(u.get("assetname", "")).upper())
            if u.get("unitype") == 0 and all(os.path.isfile(os.path.join(src, f)) for f in FILES):
                return True
    return False


def install(romfs: str) -> dict:
    """Add the pack (once). Returns {clubs, files}."""
    up, _ = U.paths(romfs)
    unis = U.load(up)
    if any(str(u.get("uniform_path", "")).startswith("A/") for u in unis["uniforms"]):
        return {"clubs": 0, "files": 0, "already": True}
    names = _names(romfs)
    next_id = max(int(u["id"]) for u in unis["uniforms"]) + 1
    new_entries, copies = [], []
    for s in SLOTS:
        if U.owned(unis, s):
            continue                                   # this slot has uniforms already (a team moved down)
        code = farm.CODES[s].upper()
        parent = farm.parent_of(s)
        aa = farm.AFFILIATES["aa"][parent]
        templates = {u["assetname"]: u for u in U.owned(unis, aa) if u.get("unitype") == 0}
        club_art = art(code)
        wanted = [(asset, folder, asset, dict(club_art["base"].get(asset, {}))) for asset, folder in ASSETS]
        wanted += [(x["asset"], x["asset"].upper(), x.get("from", "home"),
                    {"unitype": x.get("unitype", 1), "dpy_name": x.get("dpy_name", "Alt")} | x.get("set", {}))
                   for x in club_art["extra"]]
        for asset, folder, base, extra in wanted:
            t = templates.get(base)
            if not t:
                continue
            src = os.path.join(romfs, *UNI_DIR, *t["uniform_path"].split("/"), base.upper())
            if not all(os.path.isfile(os.path.join(src, f)) for f in FILES):
                continue
            e = dict(t)
            e.update({"teamabb": code, "gameid": s, "id": next_id, "teamname": names[s],
                      "uniform_path": f"A/{code}", "assetname": asset} | extra)
            next_id += 1
            new_entries.append(e)
            for f in FILES:
                copies.append((os.path.join(src, f), (*UNI_DIR, "A", code, folder, f)))
    if not new_entries:
        raise ValueError("Couldn't find Double-A uniforms to start the High-A pack from.")
    gamefiles.backup(romfs, [U.UNIS])
    added, painted = [], 0
    for src, rel in copies:
        dst = os.path.join(romfs, *rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):            # keep art already there (yours, from an earlier install of the pack)
            shutil.copy2(src, dst)
            if _patch(dst, rel[-3], rel[-2]):     # finished art shipped for this club
                painted += 1
        added.append(rel)
    gamefiles.record_added(romfs, added)
    unis["uniforms"].extend(new_entries)
    if "count" in unis:
        unis["count"] = len(unis["uniforms"])
    U.dump(unis, up)
    return {"clubs": len({e["gameid"] for e in new_entries}), "files": len(added), "painted": painted}
