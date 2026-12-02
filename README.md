# The Show Manager

A free, fan-made league setup tool for **MLB The Show 26 franchise mode** on the PC port of the Nintendo Switch
version. Set up the league before you start a new franchise: relocate teams (name, home park, logos, uniforms,
rally name, broadcast), realign them between divisions and choose their farm systems. It changes the game's own roster and
presentation files (backed up first, with a one-click return to stock); existing franchise saves aren't touched.

> **Early development (v0.7).** A local app that runs in your browser, plus a small command line. A packaged Windows app comes later.

## Important: one game install per league setup

The app changes two kinds of thing, and they behave differently:

- **Team details (city, name, abbreviation, home park)** go into the game's roster files. A **new franchise**
  copies them when you create it. An existing franchise keeps whatever it started with.
- **Relocation (logos, uniforms, rally name, broadcast)** changes the game's shared files. It takes effect as
  soon as you launch the game, **everywhere in that install**: new franchises, existing franchises, Play Now and
  every other mode.

So keep a **separate copy of the game for each league setup** (for example `C:\Games\MLB The Show 26 - My
League`). Franchises that share the same setup can live in the same install; a franchise with different
relocations needs its own install. Keep your everyday copy of the game untouched.

## Setting up a league, start to finish

Everything is set up **before you open the game**, apart from one thing the game won't take from its files:
home parks. The app writes those into the franchise for you once it's created.

**Once per league**

1. Copy the game to its own folder for this league (see above).
2. Open the app. In **Settings**, set the **game folder** (this copy) and the **game save folder** (the folder
   your `FRAN…` franchise folders are in), and leave "Set home parks in new franchises automatically" ticked.

**Before the game (in the app)**

3. **Teams:** names, abbreviations, home parks, logos, uniforms, rally names, broadcast.
4. **Realign:** move teams between divisions and leagues.
5. **Farm systems:** pick each team's Triple-A, Double-A and Single-A clubs.
6. **Settings → League file → Export**, to keep a copy of the setup.

**In the game**

7. Launch the game, go to **Franchise → New**, choose your options and team, and let it create the franchise.
8. **Quit the game** before playing a game in it.

**After creation (automatic)**

9. With the app open, it notices the new franchise as soon as the game closes and sets the home parks
   ("New franchise …: home parks set"). If the app was closed, it does this the next time you open it.
   Only franchises that haven't played a game yet are changed, so franchises under way are never touched.
   If no team has a new home park, there's nothing to do.
10. Launch the game again and play.

| Set before the first launch | Set after the franchise is created |
|---|---|
| Team names, cities, abbreviations | Home parks (automatic, step 9) |
| Divisions and leagues (realignment), schedule | |
| Farm systems and prospects | |
| Logos, uniforms, rally names, broadcast, menu videos | |

Changes made after step 7 only reach the next new franchise (see Established franchises).

## League files

Settings → **League file** saves the whole league setup (team names, home parks, logos, uniforms, rally names,
broadcast fixes, realignment and farm systems) to one small `.showleague` file. Every change you make in the app
is recorded as you go; Export writes them out in order.

**Loading** a league file puts that install's game files back to stock, then makes every change again in the
same order, so the result is identical on any install of the same game version. The file holds names and
choices only, no game data, so it's a few KB and fine to share. Custom art from Mod the Show Manager isn't
included.

Each game folder has its own record. Changes made before version 0.6, or with the command line, aren't recorded:
put back the stock game files and make the changes again in the app to get a complete league file (the app says
when a record is incomplete).

## Established franchises

A franchise save copies its teams, divisions, farm systems and players when it's created. Logos, uniforms,
rally names, broadcast and videos are read from the install every time the game runs. So once a franchise is
under way, its save and its install have to stay matched.

1. **Before you start the franchise:** finish the league setup, then **export the league file**. That file is
   how you rebuild this install later.
2. **Start the franchise** (Franchise → New) and quit the game; the app sets the home parks (steps 7–9 above).
3. **Freeze the install.** While the franchise is in progress, don't change anything in this game folder: no
   edits, no loading other league files, no putting back stock files. Even a logo change would show up in
   your running franchise and no longer match it.
4. **Keep a backup** of the league file and the franchise save folder (the `FRAN…` folder). Together they're
   everything you need.
5. **Another league, or testing:** use a separate copy of the game and point the app at it (Settings → Game
   folder). Each game folder keeps its own record, so switching back and forth is safe.
6. **New PC, reinstall or lost files:** copy the game to a new folder, point the app at it, load the league
   file, then copy the franchise save back in. The rebuilt files match the old ones exactly.
7. **Changing teams mid-franchise** (relocating in season 3, say) isn't supported: the save keeps the teams it
   started with. The way to a new setup is a new franchise in a new install (or this one, once the old
   franchise is finished).
8. **Game updates:** the app is made for Switch version 1.0.20. If the game updates, wait for an app update
   before loading or changing anything: the app's stock copies would be from the old version.

## What works

| Feature | Status |
|---|---|
| Read and verify franchise saves (checksum, backup, safe rewrite) | Working |
| List teams with their league, division and home park | Working |
| Move a team to any ballpark (including classic parks such as the Kingdome) | **Tested in-game** |
| Rename teams (city, name, abbreviation) | **Tested in-game** (scoreboard, graphics, menus) |
| Wear another team's uniforms (`swap-uniforms`) | **Tested in-game** |
| Use another team's logos (`give-logos`) | **Tested in-game** (2D logos; 3D cap, badge and videos unchanged) |
| Announcers stop naming the old team (`fix-calls`) | **Tested in-game** (play-by-play goes generic; PA uses the new name where clips exist) |
| "Go, ___!" rally name on the matchup screen | **Tested in-game** |
| Realign: swap two MLB teams between divisions/leagues (Realign tab; players, lineups, coaches, branding, videos, broadcast and the whole farm system move with each team) | **Tested in-game** (standings, schedule, rosters, logos, uniforms, farm systems). Franchise Home background colour stays with the slot |
| Team logos shown throughout the app, read from your install (including logos you've changed) | New in 0.8.0 |
| Home parks set automatically in each new franchise (Settings → game save folder) | **Tested in-game** |
| League files: export the whole setup to one `.showleague` file and rebuild it on any install (Settings) | New in 0.6.0, round trip checked byte for byte; untested in-game |
| Farm systems: pick each team's Triple-A, Double-A and Single-A clubs (Farm systems tab; clubs swap name, logos, uniforms and park; each team keeps its prospects) | **Tested in-game** (club, league and prospects in a new franchise) |
| All of the above from the app's Teams page (Relocation section) | Working; stock game files can be put back from Settings |
| Change league and division | Built, not yet tested in-game |
| Standings dashboard | Working |
| More dashboards (rosters, stats, schedule) | Planned |
| Packaged Windows app (.exe) | Planned |

## Requirements

- MLB The Show 26 for Nintendo Switch, **version 1.0.20**, dumped from your own copy and running on the PC port
  ([Fastball / mlbts-native](https://github.com/sam110411/fastball)).
- Python 3.10 or newer (`winget install Python.Python.3.12` on Windows). No other packages.

## Using it

Close the game first. A franchise save is a `FRAN...` folder holding `SAVE_000` and `SAVEINFO`.

**The app:**

```
python -m fmlib app
```

It opens in your browser at http://127.0.0.1:8765 (only reachable from your own PC). In **Settings**, set your
`FRAN...` save folder and your game folder. Edits not yet confirmed in-game are locked until you allow them.

**Command line:**

```
python -m fmlib parks                                   # every ballpark and its number
python -m fmlib teams    "<path to FRAN folder>"        # teams and their home parks
python -m fmlib set-park "<path to FRAN folder>" SEA 66 # Mariners back to the Kingdome
```

Every write first copies the save to `%APPDATA%\ShowFranchiseManager\backups\` (never inside the game's save folder). To undo, copy a backup's files back into your `FRAN...` folder.

## How it works

The save is a zlib-compressed set of the game's own "LE90" databases plus a small info file holding a SHA-256 of
the compressed data. All tables have fixed sizes, so edits are patched in place, recompressed, and the checksum is
rewritten. A team's home park is a number stored in the franchise's team table; that number is the park's position
in the game's built-in ballpark table. See [docs/FORMATS.md](docs/FORMATS.md).

## Safety

- Automatic backup before every write; a save is only rewritten if it recompresses and re-reads correctly.
- Only fields confirmed in-game are offered for editing in releases.
- Use it on a copy of your franchise until you are comfortable with it.

## Credits

See [CREDITS.md](CREDITS.md).

## Legal

This is an unofficial, non-commercial fan project. It is not affiliated with, endorsed or sponsored by Sony
Interactive Entertainment, San Diego Studio, Major League Baseball, the MLB Players Association or any team.
MLB The Show and all team, ballpark and league names belong to their owners and are used here only to identify
what the tool works with. **No game files, saves or game code are included or distributed.** You must own the game
and use files dumped from your own copy.

Licensed under the [GNU GPL v3](LICENSE).
