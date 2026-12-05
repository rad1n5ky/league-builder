"""Relocation tools that change the game's own files: logos, uniforms, the team's rally name and the
announcers. Used by the app and the command line. These apply to every save in that install; every file is
backed up first and a stock copy is kept (see gamefiles)."""
from __future__ import annotations

import os
import struct

from . import audio
from . import commentary as C
from . import gamefiles
from . import uniforms as U
from .logos import IMPORTS, LOGO_DIR, MLB_CODES, PACKS, Pack, give_logos, import_logos, sources

RALLY_FILE = ("NSW", "UI", "DISPLAYTEXT", "COMMON.NSW_EN")
RALLY_HASH = 0x80657B75          # the display-text section with the 30 "Go, ___!" names, in team order


# ---------- logos ----------
def logo_sources(romfs: str) -> list[dict]:
    p = os.path.join(romfs, *LOGO_DIR, "LOGO1.TEX")
    return sources(Pack(p)) if os.path.exists(p) else []


def apply_logos(romfs: str, slot: int, src_key: str) -> list[tuple[str, str]]:
    folder = os.path.join(romfs, *LOGO_DIR)
    names = [n for n in PACKS if os.path.exists(os.path.join(folder, n))]
    packs = [Pack(os.path.join(folder, n)) for n in names]
    if slot < 30:
        dst = MLB_CODES[slot]
    else:                                   # a minor-league club: its images are named after the slot's stock code
        from . import farm
        dst = f"{farm.level_of(slot)}_{farm.CODES[slot]}"
    done = give_logos(packs, src_key, dst)
    if not done:
        raise ValueError(f"No logos found for '{src_key}'.")
    extra = sorted({i[0] for i in IMPORTS} - set(names)) if slot < 30 else []
    gamefiles.backup(romfs, [(*LOGO_DIR, n) for n in names + extra if os.path.exists(os.path.join(folder, n))])
    for p in packs:
        p.save()
    if slot >= 30:                          # pins, patches, chalk and cap pictures exist for MLB teams only
        return done
    imported, _ = import_logos(folder, src_key, dst)
    return done + imported


# ---------- uniforms ----------
def uniform_sets(romfs: str) -> dict[int, str]:
    """Team slot -> the team whose uniforms that slot wears now (from the uniforms' team names)."""
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return {}
    out = {}
    for u in U.load(up).get("uniforms", []):
        out.setdefault(int(u.get("gameid", -1)), u.get("teamname") or f"Slot {u.get('gameid')}")
    out.pop(-1, None)
    return out


def swap_uniforms(romfs: str, a: int, b: int) -> tuple[int, int]:
    gamefiles.backup(romfs, [U.UNIS, U.RULES])
    return swap_uniforms_nobackup(romfs, a, b)


def swap_uniforms_nobackup(romfs: str, a: int, b: int) -> tuple[int, int]:
    up, rp = U.paths(romfs)
    unis, rules = U.load(up), U.load(rp)
    counts = U.swap_slots(unis, rules, a, b)
    U.dump(unis, up)
    U.dump(rules, rp)
    return counts


FRANCHISE_SLOTS = set(range(30)) | set(range(35, 125))     # MLB and the minor-league clubs a franchise uses
SET_GROUPS = {"WBC": "World Baseball Classic", "MINIS": "Mini battles", "NLB": "Negro Leagues", "NCAA": "College",
              "HS": "High school", "EXTRA": "Other", "JETER": "Other", "SKINS": "Other"}


def _set_name(name) -> str:
    """'Cuba Cuba' -> 'Cuba' (national teams repeat the country as city and name)."""
    w = str(name or "").split()
    h = len(w) // 2
    return " ".join(w[:h]) if w and len(w) % 2 == 0 and w[:h] == w[h:] else " ".join(w)


def uniform_set_sources(romfs: str) -> list[dict]:
    """Uniform sets outside the franchise (World Baseball Classic, mini battles, Negro Leagues, college...):
    [{gid, group, label, count}], grouped and sorted."""
    up, _ = U.paths(romfs)
    if not os.path.exists(up):
        return []
    sets: dict[int, dict] = {}
    for u in U.load(up).get("uniforms", []):
        gid = int(u.get("gameid", -1))
        if gid < 0 or gid in FRANCHISE_SLOTS or str(u.get("uniform_path", "")).startswith("A/"):
            continue
        grp = SET_GROUPS.get(str(u.get("uniform_path", "")).split("/")[0], "Other")
        e = sets.setdefault(gid, {"gid": gid, "group": grp, "label": _set_name(u.get("teamname")),
                                  "count": 0})
        e["count"] += 1
    order = list(dict.fromkeys(SET_GROUPS.values()))
    return sorted(sets.values(), key=lambda e: (order.index(e["group"]), e["label"]))


def use_uniform_set(romfs: str, slot: int, src: int, mode: str) -> dict:
    """Give team slot a copy of another uniform set (the source keeps its own; the copies use the same texture
    folders, so no files are copied). mode "replace": the set becomes the team's home and road and its wear rules go
    (its own uniforms stay as alternates); mode "add": the set's uniforms are added as alternates."""
    if mode not in ("replace", "add"):
        raise ValueError("Choose replace or add.")
    up, rp = U.paths(romfs)
    unis, rules = U.load(up), U.load(rp)
    if src in FRANCHISE_SLOTS:
        raise ValueError("Pick a set from outside the franchise (for teams, use the swap).")
    srcs = [u for u in unis["uniforms"] if int(u.get("gameid", -1)) == src]
    if not srcs:
        raise ValueError("That uniform set wasn't found.")
    own = U.owned(unis, slot)
    abb = own[0]["teamabb"] if own else str(slot)
    name = own[0].get("teamname", "") if own else ""
    label = _set_name(srcs[0].get("teamname"))
    gamefiles.backup(romfs, [U.UNIS, U.RULES])
    next_id = max(int(u["id"]) for u in unis["uniforms"]) + 1
    added = []
    for u in srcs:
        e = dict(u)              # same uniform_path and assetname: the game loads the set's own texture folders
        e.update({"gameid": slot, "teamabb": abb, "teamname": name, "id": next_id, "hideInFE": 0})
        next_id += 1
        if mode == "add" or u.get("unitype") != 0:
            e["unitype"] = 1 if u.get("unitype") == 0 else u.get("unitype")
            e["dpy_name"] = f"{label} {u.get('dpy_name', '')}".strip()
        added.append(e)
    if mode == "replace":
        for u in own:
            if u.get("unitype") == 0:
                u["unitype"] = 1
                u["dpy_name"] = f"Old {u.get('dpy_name', '')}".strip()
        before = len(rules["uni_rules"])
        rules["uni_rules"] = [r for r in rules["uni_rules"] if r["teamid"] != slot]
        dropped = before - len(rules["uni_rules"])
    else:
        dropped = 0
    unis["uniforms"].extend(added)
    if "count" in unis:
        unis["count"] = len(unis["uniforms"])
    if "count" in rules:
        rules["count"] = len(rules["uni_rules"])
    U.dump(unis, up)
    U.dump(rules, rp)
    return {"added": len(added), "rules": dropped, "label": label}


# ---------- rally name ("Go, ___!") ----------
def _rally_section(d: bytes) -> tuple[int, int, int]:
    """(section start, string base, count) of the rally-name table."""
    i = d.find(b"VOIDASS0")
    while i >= 0:
        if struct.unpack_from("<I", d, i + 8)[0] == RALLY_HASH:
            count = struct.unpack_from("<I", d, i + 0x10)[0]
            return i, i + 0x10, count
        i = d.find(b"VOIDASS0", i + 8)
    raise ValueError("Couldn't find the team rally names in COMMON.NSW_EN (different game version?)")


RALLY_MAX = 24        # characters (bytes) allowed per rally name; the section is rebuilt to fit


def rally_names(romfs: str) -> list[dict]:
    """[{text, max}] for the 30 teams, in slot order."""
    path = os.path.join(romfs, *RALLY_FILE)
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        d = f.read()
    return [{"text": t, "max": RALLY_MAX} for t in _rally_texts(d)]


def _rally_texts(d: bytes) -> list[str]:
    s, base, n = _rally_section(d)
    offs = [struct.unpack_from("<Q", d, base + 0x28 + 8 * k)[0] for k in range(n)]
    return [d[base + o:d.index(b"\0", base + o)].decode("utf-8", "replace") for o in offs]


def _rebuild_rally(d: bytes, texts: list[str]) -> bytes:
    """The language file with the rally-name section rebuilt around new names (any length).

    The file is a header with a table of sections (hash, offset) and the sections back to back; each section is
    "VOIDASS0", hash, payload size, payload. The rally payload is a 0x28-byte header, a table of 8-byte offsets
    (from the payload start) and the zero-ended strings, padded to 16 bytes. Sections after it move by the change
    in size, so their offsets in the header table and the file size in the header are updated."""
    s, base, n = _rally_section(d)
    if len(texts) != n:
        raise ValueError("Wrong number of rally names.")
    old_size = struct.unpack_from("<I", d, s + 0x0C)[0]
    table = 0x28
    strings = bytearray()
    offs = []
    first = table + 8 * n
    for t in texts:
        offs.append(first + len(strings))
        strings += t.encode("utf-8") + b"\0"
    payload = bytearray(d[base:base + table]) + b"".join(struct.pack("<Q", o) for o in offs) + strings
    payload += b"\0" * (-len(payload) % 16)
    new_size = len(payload)
    delta = new_size - old_size
    out = bytearray(d[:s + 0x0C]) + struct.pack("<I", new_size) + payload + d[base + old_size:]
    if delta:
        count = struct.unpack_from("<I", out, 0x20)[0]
        moved = 0
        for k in range(count + 1):
            pos = 0x28 + 16 * k
            if pos + 8 > s:
                break
            off = struct.unpack_from("<Q", out, pos)[0]
            if base + old_size <= off < len(d) and d[off:off + 8] == b"VOIDASS0":
                struct.pack_into("<Q", out, pos, off + delta)
                moved += 1
        struct.pack_into("<I", out, 0x0C, len(out))
    check = _rally_texts(bytes(out))
    if check != texts:
        raise ValueError("The rally names didn't read back correctly; nothing was changed.")
    return bytes(out)


def _write_rally(romfs: str, values: dict[int, str]) -> None:
    path = os.path.join(romfs, *RALLY_FILE)
    with open(path, "rb") as f:
        d = f.read()
    texts = _rally_texts(d)
    for slot, text in values.items():
        texts[slot] = text
    out = _rebuild_rally(d, texts)
    with open(path, "wb") as f:
        f.write(out)


def swap_rally_nobackup(romfs: str, a: int, b: int) -> str:
    """Exchange two teams' rally names. Returns what happened."""
    names = rally_names(romfs)
    _write_rally(romfs, {a: names[b]["text"], b: names[a]["text"]})
    return "swapped"


def set_rally(romfs: str, slot: int, text: str) -> str:
    raw = text.strip().encode("utf-8")
    if not raw:
        raise ValueError("The rally name can't be empty.")
    if len(raw) > RALLY_MAX:
        raise ValueError(f"Too long: {RALLY_MAX} characters fit (^e^ counts as 3).")
    gamefiles.backup(romfs, [RALLY_FILE])
    _write_rally(romfs, {slot: text.strip()})
    return text.strip()


# ---------- announcers ----------
def fix_calls(romfs: str, slot: int, city: str, name: str, loc_id: int, name_id: int) -> dict:
    if not 0 <= slot < 30:
        raise ValueError("Only Major League slots (0-29) have their own commentary.")
    locs, names = audio.load(romfs)
    loc = loc_id if loc_id in locs else C.lookup_id(locs, city)
    nid = name_id if name_id in names else C.lookup_id(names, name)
    folder = C.banks_folder(romfs)
    C.relocate(folder, slot, city, name, loc, nid, write=False)      # check it all reads before backing up
    dest = gamefiles.backup(romfs, [(*C.AUDIO_DIR, b + ".TBL") for b in C.present(folder)])
    report = C.relocate(folder, slot, city, name, loc, nid)
    path = os.path.join(dest, "calls-changed.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("bank\tsample\thow\twas\t\tnow\n" + "\n".join(report) + "\n")
    kinds: dict[str, int] = {}
    for line in report:
        k = line.split("\t")[2].split(" (")[0]
        kinds[k] = kinds.get(k, 0) + 1
    return {"lines": len(report), "kinds": kinds, "report": path, "old": C.MLB[slot][1][0]}
