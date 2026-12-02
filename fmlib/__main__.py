"""Command line. Team codes are the game's own (stl, sea, nas...); team slots are numbers (0-29 MLB, 35-64 AAA).

    python -m fmlib app                       (opens the app in your browser)
    python -m fmlib teams   <save folder>
    python -m fmlib parks
    python -m fmlib set-park <save folder> <team> <park number>
    python -m fmlib give-logos <game folder> <from code> <to code>    e.g. give-logos "C:\\Games\\..." nas stl
    python -m fmlib swap-uniforms <game folder> <slot A> <slot B>   e.g. swap-uniforms "C:\\Games\\..." 24 51
    python -m fmlib roster-division <game folder> <slot> <0-5>      (experiment: division in the game's roster files)
    python -m fmlib swap-team-files <game folder> <slot A> <slot B>   (videos and bat weights only)
    python -m fmlib restore-stock <game folder>                     (puts back every game file this app changed)
    python -m fmlib list-logos <game folder> <code> [<code>...]     e.g. list-logos "C:\\Games\\..." stl nas
        (every image in the game's UI texture packs whose name mentions those team codes)
    python -m fmlib list-text <game folder> <word>                  e.g. list-text "C:\\Games\\..." Redbirds
    python -m fmlib replace-text <game folder> <old> <new>          e.g. replace-text "C:\\Games\\..." Redbirds Stars
        (menu text; the new text can't be longer than the old)
    python -m fmlib fix-calls <game folder> <save folder> <team>     e.g. fix-calls "C:\\Games\\..." "...FRAN..." NAS
        (announcers stop naming the team that used to be in that slot; uses the save's city, name and calls)

<save folder> is a FRAN... folder holding SAVE_000 and SAVEINFO. Close the game first.
Every write backs the save up to %APPDATA%\\ShowFranchiseManager\\backups first.
"""
from __future__ import annotations

import os
import re
import sys

from .parks import BY_ID, PARKS
from .save import FranchiseSave
from .teams import DIVISIONS, Teams, park_name


def cmd_teams(folder):
    s = FranchiseSave(folder)
    print(s.label)
    for t in Teams(s.db).teams[:30]:
        print(f"{t.index:3} {t.short:<4} {t.full:<26} {DIVISIONS.get(t.division, t.division):<11} {park_name(t.park)}")


def cmd_parks():
    for p in PARKS:
        print(f"{p['id']:4}  {p['name']:<32} {p['city']:<18} {p['kind']}")


def cmd_set_park(folder, team, park):
    park = int(park)
    if park not in BY_ID:
        sys.exit(f"{park} is not a playable park number (see: python -m fmlib parks)")
    s = FranchiseSave(folder)
    teams = Teams(s.db)
    t = teams.find(team)
    from .app import backup_root
    backup = s.backup(backup_root())
    before = park_name(t.park)
    t = teams.set(t, park=park)
    s.write()
    print(f"{t.full}: {before} -> {park_name(t.park)}  (backup: {backup})")


def _game_files(game_folder, rel_paths):
    """Back up these game files (and keep stock copies) before changing them. Returns romfs."""
    from . import gamefiles
    romfs = find_romfs_or_exit(game_folder)
    try:
        dest = gamefiles.backup(romfs, rel_paths)
    except (gamefiles.GameRunning, FileNotFoundError) as e:
        sys.exit(str(e))
    print(f"Backed up originals to {dest}")
    _game_files.last = dest
    return romfs


def _run(fn, *a):
    from . import gamefiles
    try:
        return fn(*a)
    except (gamefiles.GameRunning, ValueError, FileNotFoundError) as e:
        sys.exit(str(e))


def cmd_give_logos(game_folder, src, dst):
    """dst: a major-league team code (stl) or slot number; src: a code (nas) or family_code (aaa_col)."""
    from . import branding
    from .logos import MLB_CODES
    romfs = find_romfs_or_exit(game_folder)
    slot = int(dst) if dst.isdigit() else (MLB_CODES.index(dst.lower()) if dst.lower() in MLB_CODES else None)
    if slot is None:
        sys.exit(f"'{dst}' isn't a major-league team code ({', '.join(MLB_CODES)}).")
    done = _run(branding.apply_logos, romfs, slot, src)
    print(f"{len(done)} images of {MLB_CODES[slot].upper()} now show {src.upper()}'s logos:")
    for s_, d in done:
        print(f"    {d:<44} <- {s_}")
    print("Left as they are: TV network branding, the stadium logo, the city skyline and backgrounds.")


def cmd_list_logos(game_folder, *codes):
    import glob
    from .logos import LOGO_DIR, Pack
    romfs = find_romfs_or_exit(game_folder)
    rx = re.compile(r"(^|[_\-])(" + "|".join(re.escape(c.lower()) for c in codes) + r")($|[_\-.\d])")
    for path in sorted(glob.glob(os.path.join(romfs, *LOGO_DIR, "*.TEX"))):
        try:
            p = Pack(path)
        except (ValueError, OSError) as e:
            print(f"{os.path.basename(path)}: skipped ({e})")
            continue
        names = [n for n in p.entries if rx.search(n)]
        print(f"{os.path.basename(path)}: {len(p.entries)} images" + (", e.g. " + ", ".join(list(p.entries)[:3])
                                                                       if not names else ""))
        for n in sorted(names):
            w, h, fmt = p.info(n)
            print(f"    {n:<40} {w}x{h} fmt {fmt}")


def cmd_list_text(game_folder, word):
    from .uitext import lang_files, strings_with
    romfs = find_romfs_or_exit(game_folder)
    for path in lang_files(romfs):
        with open(path, "rb") as f:
            hits = strings_with(f.read(), word)
        for _, text in hits:
            print(f"{os.path.relpath(path, romfs)}:  {text}")


def cmd_replace_text(game_folder, old, new):
    from .uitext import lang_files, replace
    romfs = find_romfs_or_exit(game_folder)
    plans = []
    for path in lang_files(romfs):
        with open(path, "rb") as f:
            data = bytearray(f.read())
        done = replace(data, old, new)
        if any(not d[1].startswith("(skipped") for d in done):
            plans.append((path, data, done))
        elif done:
            plans.append((path, None, done))
    if not plans:
        sys.exit(f"No menu text contains '{old}'.")
    _game_files(game_folder, [tuple(os.path.relpath(p, romfs).split(os.sep)) for p, d, _ in plans if d])
    for path, data, done in plans:
        if data is not None:
            with open(path, "wb") as f:
                f.write(data)
        for was, now in done:
            print(f"{os.path.relpath(path, romfs)}:  {was}  ->  {now}")


def cmd_swap_uniforms(game_folder, a, b):
    from . import branding
    romfs = find_romfs_or_exit(game_folder)
    mu, mr = _run(branding.swap_uniforms, romfs, int(a), int(b))
    print(f"Swapped {mu} uniforms and {mr} wear rules between team slots {a} and {b}.")


def cmd_fix_calls(game_folder, save_folder, team):
    from . import branding
    s = FranchiseSave(save_folder)
    try:
        t = Teams(s.db).find(team)
    except KeyError as e:
        sys.exit(str(e).strip("'\""))
    romfs = find_romfs_or_exit(game_folder)
    r = _run(branding.fix_calls, romfs, t.index, t.city, t.name, t.audio_location, t.audio_name)
    print(f"{r['lines']} lines that named the {r['old']} now say {t.name} / {t.city}, go generic or stay quiet:")
    for k, n in sorted(r["kinds"].items(), key=lambda x: -x[1]):
        print(f"  {n:4}  {k}")
    print(f"Every change is listed in {r['report']}")


def cmd_roster_division(game_folder, slot, division):
    """Experiment: set a team's division in the game's own roster files (FRONTEND/STATS/ROSTERS*.BIN)."""
    from .le90 import LE90File
    romfs = find_romfs_or_exit(game_folder)
    slot, division = int(slot), int(division)
    if not (0 <= slot < 30 and division in DIVISIONS):
        sys.exit("Slot 0-29 and division 0-5 (0 AL East, 1 AL Central, 2 AL West, 3 NL East, 4 NL Central, 5 NL West).")
    rels = [("FRONTEND", "STATS", n) for n in ("ROSTERS.BIN", "ROSTERS_INJ.BIN", "ROSTERS_LIVE.BIN")]
    rels = [r for r in rels if os.path.exists(os.path.join(romfs, *r))]
    _game_files(game_folder, rels)
    for rel in rels:
        path = os.path.join(romfs, *rel)
        with open(path, "rb") as f:
            db = LE90File(f.read())
        t = db.table("D_TEAM_PROF")
        db.patch(t, slot, "DIVISION_INX", division)
        db.patch(t, slot, "LEAGUE_INX", 0 if division < 3 else 1)
        with open(path, "wb") as f:
            f.write(db.raw)
        print(f"{'/'.join(rel)}: {t.rows[slot]['SHORT_NAME']} -> {DIVISIONS[division]}")


def cmd_swap_team_files(game_folder, a, b):
    """Swap only the team videos and bat weights of two slots (catch-up for swaps made before v0.4.2)."""
    from . import realign
    romfs = find_romfs_or_exit(game_folder)
    pairs = realign.team_file_pairs(romfs, int(a), int(b))
    if not pairs:
        sys.exit("No team videos found for those slots.")
    _game_files(game_folder, [p for pair in pairs for p in pair])
    realign.swap_files(romfs, pairs)
    print(f"Swapped {len(pairs)} team files between slots {a} and {b}.")


def cmd_restore(game_folder):
    from . import gamefiles
    romfs = find_romfs_or_exit(game_folder)
    done = _run(gamefiles.restore_stock, romfs)
    from . import league
    league.reset(romfs, league.load(romfs).get("name", ""))
    print("\n".join(done) if done else "Nothing to restore: no game files have been changed by this app.")


def find_romfs_or_exit(game_folder):
    from .audio import find_romfs
    return find_romfs(game_folder) or sys.exit(f"No game data (romfs) found under {game_folder}")


def main(argv):
    if argv[:1] == ["app"]:
        from .app import run
        run("--no-browser" not in argv)
    elif len(argv) >= 2 and argv[0] == "teams":
        cmd_teams(argv[1])
    elif argv[:1] == ["parks"]:
        cmd_parks()
    elif len(argv) == 4 and argv[0] == "set-park":
        cmd_set_park(*argv[1:])
    elif len(argv) == 4 and argv[0] == "give-logos":
        cmd_give_logos(*argv[1:])
    elif len(argv) >= 3 and argv[0] == "list-logos":
        cmd_list_logos(*argv[1:])
    elif len(argv) == 3 and argv[0] == "list-text":
        cmd_list_text(*argv[1:])
    elif len(argv) == 4 and argv[0] == "replace-text":
        cmd_replace_text(*argv[1:])
    elif len(argv) == 4 and argv[0] == "roster-division":
        cmd_roster_division(*argv[1:])
    elif len(argv) == 4 and argv[0] == "swap-team-files":
        cmd_swap_team_files(*argv[1:])
    elif len(argv) == 2 and argv[0] == "restore-stock":
        cmd_restore(argv[1])
    elif len(argv) == 4 and argv[0] == "fix-calls":
        cmd_fix_calls(*argv[1:])
    elif len(argv) == 4 and argv[0] == "swap-uniforms":
        cmd_swap_uniforms(*argv[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
