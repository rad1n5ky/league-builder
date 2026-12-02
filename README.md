# rad1n5ky's League Builder

A free, fan-made league setup tool for **MLB The Show 26 franchise mode** on the PC port of the Nintendo Switch
version. Set up the league before you start a new franchise: relocate teams (name, home park, logos, uniforms,
rally name, broadcast), realign them between divisions and choose their farm systems, then save the whole setup to
one shareable league file. It changes the game's own roster and presentation files (backed up first, with a
one-click return to stock). The only save it writes to is a brand-new franchise, to give it its home parks.

> **Version 1.1.** A local app that runs in your browser (as a Windows exe or from the source), plus a small command line.
> Earlier versions were called The Show Manager; settings, league records and backups move over by themselves.

## Important: one game install per league setup

The app changes two kinds of thing, and they behave differently:

- **Team details, realignment and farm systems** go into the game's roster files. A **new franchise** copies
  them when you create it (home parks are added to it right after). An existing franchise keeps whatever it
  started with.
- **Relocation (logos, uniforms, rally name, broadcast, videos)** changes the game's shared files. It takes
  effect as soon as you launch the game, **everywhere in that install**: new franchises, existing franchises,
  Play Now and every other mode.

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
broadcast fixes, realignment and farm systems) to one small `.league` file (`.showleague` from earlier versions loads too). Every change you make in the app
is recorded as you go; Export writes them out in order.

**Loading** a league file puts that install's game files back to stock, then makes every change again in the
same order, so the result is identical on any install of the same game version. The file holds names and
choices only, no game data, so it's a few KB and fine to share. Custom art from Mod the Show Manager isn't
included.

Repeating a change (the same logos again, a team or rally name changed twice) replaces the earlier one in the
record, and Settings lets you remove any recorded change: the game files go back to stock and the rest is made
again. Each game folder has its own record. Changes made before version 0.6, or with the command line, aren't recorded:
put back the stock game files and make the changes again in the app to get a complete league file (the app says
when a record is incomplete).

## Using it with Mod the Show Manager

[Mod the Show Manager](https://github.com/elripalda/ModTheShowManager) (custom logos, uniforms, stadium
branding) and this app change some of the same game files. Mod the Show Manager's **Apply** rebuilds the files it
manages from stock, which removes this app's league changes. So:

1. **Mod the Show Manager first:** switch on your mods and Apply. Leave roster mods off; this app's league lives
   in the same roster files.
2. **Then this app.** It notices the reset ("N game files were changed by another tool") and offers **Rebuild
   league**, which makes your recorded changes again on top of the files as they are, keeping the mods. Loading a
   league file at that point also builds on top.
3. **Whenever you Apply in Mod the Show Manager again,** press **Rebuild league** here afterwards.

"Put back the stock game files" here also undoes the other tool's edits to the files this app has changed; apply
your mods again afterwards, then Rebuild.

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

| Feature | Where | Status |
|---|---|---|
| Rename teams (city, name, abbreviation) | Teams | **Tested in-game** (scoreboard, graphics, menus) |
| Home parks, including classic parks such as the Kingdome (only parks that passed testing are listed) | Teams | **Tested in-game** |
| Home parks set automatically in each new franchise | Settings | **Tested in-game** |
| Another team's logos (logos, badge, pins, chalk, cap picture) | Teams → Relocation | **Tested in-game** |
| Another team's uniforms (swapped both ways) | Teams → Relocation | **Tested in-game** |
| "Go, ___!" rally name on the matchup screen | Teams → Relocation | **Tested in-game** |
| Announcers stop naming the old team | Teams → Relocation | **Tested in-game** (play-by-play goes generic; PA uses the new name where clips exist) |
| Realign: swap two MLB teams between divisions and leagues; name, park, branding, videos, broadcast, players, coaches and the whole farm system move with each team | Realign | **Tested in-game** (standings, schedule, rosters, logos, uniforms, farm systems). The Franchise Home background colour stays with the slot |
| Farm systems: each team's Triple-A, Double-A and Single-A clubs; clubs take their name, logos, uniforms and park, each team keeps its prospects | Farm systems | **Tested in-game** |
| League files: export the whole setup and rebuild it on any install | Settings | **Tested in-game** (export, back to stock, load, new franchise) |
| Team logos throughout the app, read from your install | Everywhere | Working |
| Themes: dark, light, colour-blind friendly | Settings | Working |
| Packaged Windows app (`LeagueBuilder.exe`), built by GitHub for each release | Releases | New in 1.1.0 |
| Put back the stock game files | Settings | Working |
| Works alongside Mod the Show Manager: spots when its Apply resets the files and rebuilds the league on top | Every tab (banner), Settings | **Tested in-game** (MTSM menus, uniforms and stadium branding with a full league) |

## Planned

- **Relocation swaps with minor-league clubs.** For example, the Cardinals move to Nashville while the Nashville
  Sounds become a St. Louis club: city, name, abbreviation, home park, logos and uniforms swap between the MLB team
  and the minor-league club, and each roster stays where it is. Branding the minors don't have (pins, badges,
  chalk logos, cap pictures, menu videos, rally names, broadcast calls) stays with the MLB team.
- **Rename and rebrand minor-league clubs** on their own.
- **App icon** (the packaged app uses the default icon until one is added to `assets`).

## Requirements

- MLB The Show 26 for Nintendo Switch, **version 1.0.20**, dumped from your own copy and running on the PC port
  ([Fastball / mlbts-native](https://github.com/sam110411/fastball)).
- Python 3.10 or newer (`winget install Python.Python.3.12` on Windows). No other packages.

## Using it

**Windows app:** download `LeagueBuilder.exe` from the latest release and double-click it. No Python needed. A
small window opens (keep it open while you use the app; close it to stop) and the app opens in your browser at
http://127.0.0.1:8765, reachable only from your own PC. The exe isn't code-signed, so Windows may show "Windows
protected your PC" the first time: choose **More info → Run anyway**. Starting it again while it's running just
opens the app.

**From the source:** double-click **`Run League Builder.bat`** (or run `python -m fmlib app`).

Close the game before making changes; the app refuses to write while it's running. In **Settings**, set the game
folder (your league's copy of the game) and the game save folder (`…\profile\save` inside it). Then follow
[Setting up a league](#setting-up-a-league-start-to-finish).

**Artwork:** `assets\banner.png` (wide, in the header) and `assets\icon.png` / `.ico` (square: browser tab and
the exe's icon). With the exe, an `assets` folder next to `LeagueBuilder.exe` overrides the built-in artwork.

**Command line** (for testing and troubleshooting; changes made here aren't recorded in league files):

```
python -m fmlib                                         # every command, with examples
python -m fmlib parks                                   # every ballpark and its number
python -m fmlib teams    "<path to FRAN folder>"        # a franchise's teams and home parks
python -m fmlib restore-stock "<game folder>"           # put back every game file the app changed
```

Every write is backed up first to `%APPDATA%\LeagueBuilder\backups\` (never inside the game's folders),
and the app keeps a stock copy of each game file it has changed so Settings can put them all back.

## How it works

A new franchise copies its teams from the game's roster files (`FRONTEND/STATS/ROSTERS*.BIN`, the same "LE90"
database format the saves use), so names, realignment and farm systems are written there before the franchise
exists. Divisions and farm-system links belong to a team's slot, so realigning and choosing farm clubs move teams
between slots. Logos, uniforms, rally names, broadcast and videos live in the game's shared files and are swapped
or repointed in place. Home parks are the one thing the game resets when it creates a franchise, so the app
writes them into the new save afterwards (recompressed, with its checksum rewritten). The details are in
[docs/FORMATS.md](docs/FORMATS.md).

## Safety

- Automatic backup before every write, and a stock copy of every game file the app changes.
- Saves are only rewritten if they recompress and read back correctly, and only franchises that haven't played
  a game yet are changed automatically.
- Nothing is written while the game is running.
- See [SECURITY.md](SECURITY.md) for what the app can reach and how to report a problem.

## Credits

See [CREDITS.md](CREDITS.md).

## Legal

This is an unofficial, non-commercial fan project. It is not affiliated with, endorsed or sponsored by Sony
Interactive Entertainment, San Diego Studio, Major League Baseball, the MLB Players Association or any team.
MLB The Show and all team, ballpark and league names belong to their owners and are used here only to identify
what the tool works with. **No game files, saves or game code are included or distributed.** You must own the game
and use files dumped from your own copy.

Licensed under the [GNU GPL v3](LICENSE).
