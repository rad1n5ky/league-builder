# League Builder user guide

Everything the app does, tab by tab, and the workflows that tie it together. For quick answers see the
[FAQ](FAQ.md); for file formats see [FORMATS.md](FORMATS.md).

- [Before you start](#before-you-start)
- [Installing and running](#installing-and-running)
- [The big idea: slots, files and saves](#the-big-idea-slots-files-and-saves)
- [Workflow: a new league](#workflow-a-new-league)
- [Workflow: between seasons](#workflow-between-seasons)
- [Workflow: custom art with Mod the Show Manager](#workflow-custom-art-with-mod-the-show-manager)
- [Workflow: keeping a franchise safe](#workflow-keeping-a-franchise-safe)
- [Teams tab](#teams-tab)
- [Realign tab](#realign-tab)
- [Farm systems tab](#farm-systems-tab)
- [Franchise tab](#franchise-tab)
- [Settings tab](#settings-tab)
- [League files](#league-files)
- [Header: launch button and save watcher](#header-launch-button-and-save-watcher)
- [Backups, stock copies and undo](#backups-stock-copies-and-undo)
- [Your game settings (difficulty, sliders)](#your-game-settings-difficulty-sliders)
- [Command line](#command-line)
- [Limits](#limits)

## Before you start

- **Game:** MLB The Show 26 for Nintendo Switch, **version 1.0.20**, dumped from your own copy and running on the
  PC port ([Fastball / mlbts-native](https://github.com/sam110411/fastball)). Other versions and the console
  games aren't supported.
- **A copy of the game just for this league.** Relocation changes (logos, uniforms, broadcast) show up in every
  mode of the install you point the app at. Copy the whole game folder (for example to
  `C:\Games\MLB The Show 26 - My League`) and keep your everyday copy untouched.
- **Windows.** The app runs in your browser on your own PC.

## Installing and running

**Windows app (recommended):** download `LeagueBuilder.exe` from the latest release and double-click it. A
small window opens; keep it open while you use the app and close it to stop. The app opens in your browser at
http://127.0.0.1:8765, reachable only from your own PC. The exe isn't code-signed, so the first time Windows may
say "Windows protected your PC": choose **More info → Run anyway**. Starting it again while it's running just
opens the app.

**From the source:** install Python 3.10 or newer (`winget install Python.Python.3.12`), then double-click
**`Run League Builder.bat`** (or run `python -m fmlib app`). No other packages are needed.

**First run:** the app opens on Settings. Set the **game folder** (your league's copy; the folder with
`game\romfs` inside) and the **game save folder** (`<game folder>\profile\save`). Press **Save settings**.

**Artwork:** `assets\banner.png` (wide, in the header) and `assets\icon.png` / `.ico` (square: browser tab and
the exe's icon). With the exe, an `assets` folder next to `LeagueBuilder.exe` overrides the built-in artwork.

The app's own files (settings, league records, stock copies, backups) live in `%APPDATA%\LeagueBuilder`.
Versions before 1.0 used `%APPDATA%\ShowFranchiseManager`; it's moved over by itself.

## The big idea: slots, files and saves

Three things are worth knowing, because every feature follows from them.

1. **Teams live in slots.** The game has 154 team slots: 0–29 are the Major League teams (five per division,
   AL East first, NL West last), 35–64 Triple-A, 65–94 Double-A, 95–124 Single-A, and the rest All-Star,
   college and special teams. **Divisions, the schedule and farm-system links belong to the slot, not the
   team.** So moving a team to another division means swapping slots with the team that's there, and giving a
   team a new minor-league club means moving the club into that team's affiliate slot.
2. **Two kinds of game file.**
   - **Roster files** (team names, cities, abbreviations, home parks, rosters): a **new franchise copies them
     when it's created**. After that, the franchise has its own copy in its save.
   - **Shared files** (logos, uniforms, rally names, broadcast, menu videos): the game reads these **every
     time it runs**, in every mode and every franchise in that install.
3. **Saves.** A franchise is a `FRAN…` folder (`SAVE_000` + `SAVEINFO`) in the game save folder. The app writes
   to a save only to give a new franchise its home parks, and when you ask it to between seasons. Every save
   write is backed up first.

## Workflow: a new league

1. **Copy the game** to its own folder and point the app at it (Settings).
2. **Teams:** rename teams, pick home parks, apply logos and uniforms, set rally names, fix the broadcast, or
   swap a team with a minor-league club.
3. **Realign:** swap teams between divisions and leagues.
4. **Farm systems:** pick each team's Triple-A, Double-A and Single-A clubs.
5. **Settings → League file → Export** to keep a copy of the setup.
6. **Launch the game**, go to **Franchise → New**, pick your options and team, and let it create the franchise.
7. **Quit the game** before playing a game in it.
8. With the app open, it spots the new franchise as soon as the game closes and writes the home parks into it
   ("New franchise …: home parks set"). If the app was closed, it does this the next time you open it.
   Only first-season franchises with no games played are changed automatically.
9. **Launch again and play.**

Why the extra step for parks: the game resets every team to its usual park when it creates a franchise, so
parks are the one thing that has to be written into the save afterwards. Everything else is in place before
the first launch.

## Workflow: between seasons

A franchise under way can be relocated, renamed and realigned, and its farm systems and club swaps changed, at
**spring training of a new season, before any games**. That's when the game has moved last season into the
history tables and started the new one empty. The schedule is the same template every year and belongs to the
slots, as do the divisions, so nothing needs rebuilding.

1. In the game, sim through the offseason to **spring training**, save and quit.
2. Back up the franchise's `FRAN…` folder and export the league file (Settings).
3. **Relocate, rename, club swaps, farm systems:** make the changes on the Teams and Farm systems tabs as usual,
   including logos, uniforms, rally name and broadcast. Then on the **Franchise** tab press **Check what
   changes**, review the list, and press **Update franchise**.
4. **Realign:** on the **Franchise** tab, pick two teams and press **Swap in franchise**.
5. Export the league file again, launch the game and play the new season.

The Franchise tab refuses to change a franchise that isn't at spring training with no games played.

## Workflow: custom art with Mod the Show Manager

[Mod the Show Manager](https://github.com/elripalda/ModTheShowManager) (MTSM) handles custom logos, uniforms and
stadium branding. League Builder handles the league. They change some of the same files, and MTSM's **Apply**
rebuilds the files it manages from stock, which wipes League Builder's changes in those files. So:

1. **MTSM first:** switch on your mods and Apply. Leave roster mods off; the league lives in the roster files.
   MTSM keeps mods in `<game folder>\mods`, so a new install needs that folder copied over.
2. **Then League Builder.** It notices the reset (a banner: "N game files were changed by another tool") and
   offers **Rebuild league**, which makes your recorded changes again on top of the files as they are, keeping
   the mods. Loading a league file at that point also builds on top.
3. **Whenever you Apply in MTSM again,** press **Rebuild league** afterwards.

Tips: put custom art on teams' **original** codes and parks, so it follows them through relocations and
realignment, and don't use **Logos from** on a team that has custom logos (it would replace them).

## Workflow: keeping a franchise safe

A franchise and its install have to stay matched: the save holds the teams and players, the install holds the
logos, uniforms and broadcast.

1. **Export the league file** before you start the franchise and after every between-seasons change.
2. **Freeze the install during a season.** No edits, no loading league files, no putting back stock files. Even a
   logo change shows up in your running franchise straight away.
3. **Back up** the league file and the `FRAN…` folder. Together they're everything you need.
4. **Another league, or testing:** use another copy of the game and point the app at it. Each game folder keeps its
   own record, so switching back and forth is safe.
5. **New PC or reinstall:** copy the game to a new folder, point the app at it, load the league file, then copy
   the `FRAN…` folder back in. The rebuilt files match the old ones exactly.
6. **Game updates:** wait for an app update before changing anything; the app's stock copies would be from the
   old version.

## Teams tab

The 30 Major League teams in two lists (AL and NL, grouped by division) with their logos, plus an editor.

- **Home parks in the lists:** change any team's park from its row, then **Save all** (or **Discard**).
  **Restore all home stadiums** queues every team back to its usual park; press Save all to keep it.
- **Park list:** only parks that loaded correctly in testing are offered, grouped as MLB, Minor league, Classic &
  special (Kingdome, Polo Grounds, Tokyo Dome, Field of Dreams and others), Negro Leagues and Spring training.
  Parks that load something else (Oakland Coliseum, Create-a-Stadium, Little League venues) are hidden.
- **Editor** (click a team):
  - **City, Name, Abbreviation** (19, 19 and 4 characters) and **Home park**, then **Save team**. New
    franchises start with these; a franchise under way takes them between seasons.
  - **Relocation** (shows up everywhere in the install as soon as you launch the game):
    - **Logos from:** give the team another team's logos everywhere the majors show one: main logos, City
      Connect, stats-page badge, pins, chalk logo and cap picture. Sources include every MLB team, minor-league
      club, Negro Leagues team, World Baseball Classic nation and the game's other teams. A preview shows the logo.
    - **Uniforms:** swap this team's uniforms (and the rules for when each is worn) with another team's, both
      ways. Swap again to undo.
    - **Rally name:** the "Go, ___!" line on the matchup screen, up to the length the game allows for that team
      (add `^e^` for ™).
    - **Broadcast → Update:** announcers stop naming the team that used to be in the slot. Play-by-play goes
      generic where there's no recording of the new name; the PA uses the new name where clips exist.
  - **Swap with a minor-league club:** trade identities with a Triple-A, Double-A or Single-A club. The MLB
    team takes the club's name, logos (everywhere the majors have one), uniforms and rally name; the club
    becomes the MLB team in the minors with its logo, uniforms and park. **Rosters stay put**, as do the
    divisions, coaches, broadcast ids, menu videos and the club's parent organisation. Afterwards, pick a home
    park for the MLB team, press Broadcast → Update, and move the club on Farm systems if you like.

## Realign tab

A grid of the six divisions. Click a team, then the team it should swap places with, and confirm. Everything goes
with each team: name, park, logos, uniforms, broadcast, videos, players, coaches and its whole farm system
(prospects included). Swap the same two again to undo.

This sets up **new franchises**. For a franchise already under way, realign on the **Franchise** tab between
seasons instead; the Realign tab only changes the game files, so the franchise's players wouldn't move.

## Farm systems tab

Every team's Triple-A, Double-A and Single-A club, with logos, in two lists. Pick a club from another
organisation and the two teams trade clubs; press **Save all** (or **Discard**).

- A club takes its name, logos, uniforms and park with it and plays in the league of the organisation it joins.
- **Each team keeps its own prospects.** Players belong to the affiliate slot, so the club's new parent's
  prospects now play for it.
- A new franchise uses these links from the start. A franchise under way takes them between seasons (Franchise
  tab → Update franchise).

## Franchise tab

For franchises already under way. Press **Find franchises** (then **Refresh** after playing), and pick one from
the list (your team and date, newest first). A status line says whether it's ready: **spring training, no games
played**. Anything else is refused, with a note on what to do.

- **Relocate, rename, club swaps and farm systems → Check what changes:** compares the franchise with the league
  in the game files and lists each team whose name, city, abbreviation or park would change. **Update
  franchise** writes them into the save. Players, records and history stay with their places, as in a real
  relocation.
- **Realign → Swap in franchise:** pick two Major League teams. They swap places in the save and in the game files
  together. Each team takes its players and contracts, farm system and prospects, lineups, coaches, scouts,
  finances, draft position, free-agent lists, records and history, and plays its new place's schedule. If you
  control one of them, you keep controlling it. Swap the same two again to undo.
  - If the franchise doesn't match the league yet (say you renamed a team), it asks you to update it first.
  - If teams were realigned on the Realign tab instead (game files only), Check what changes spots it and says so.

Each change backs the save up to `%APPDATA%\LeagueBuilder\backups` first and keeps the save's name in step with
your team.

## Settings tab

- **Game folder** (your league's copy) and **Game exe** (found automatically; set it if Launch game can't find it).
- **Heading font:** a `.ttf`, `.otf` or `.woff` file of your own for the headings; blank uses Anton.
- **Theme:** dark, light, or colour-blind friendly (blue/orange instead of green/red, with changes also marked by
  shape).
- **Game files:** how many game files differ from stock in this install, with the list.
  - **These are stock: use this install's copies:** for when the app's stock copies came from another install
    that had mods (the list shows files you never changed here). The old copies are kept in the backups folder.
  - **Put back the stock game files:** every file the app has changed goes back to stock, and the league record
    is cleared. Franchise saves aren't touched. Other tools' edits to the same files are reset too.
- **Home parks in new franchises:** the **game save folder**, the **automatic** switch, the watcher's status
  line, and **Apply home parks now** (writes the parks into the newest franchise, or a `FRAN…` folder you enter).
- **League file:** see below.

## League files

Every change you make in the app is recorded as you go, per game folder. **Settings → League file**:

- **Export** writes the whole setup (names, parks, logos, uniforms, rally names, broadcast fixes, club swaps,
  realignment and farm systems) to one small `.league` file, a few KB, fine to share. It holds names and
  choices only, no game data, and no custom art from MTSM.
- **Load a league file…** builds that league on any install of the same game version. If this install already has
  league changes, they're removed first (back to stock); otherwise it builds on top of the files as they are,
  keeping other tools' mods. Existing franchise saves aren't touched.
- **Rebuild league** makes the recorded changes again on top of the current files, after another tool reset them.
- **Remove** (next to each recorded change): the files go back to stock and every other change is made again.
- Repeating a change (the same team renamed twice, say) replaces the earlier one in the record.
- `.showleague` files from versions before 1.0 load too. Changes made with the command line, or before version
  0.6, aren't recorded; the app says when a record is incomplete.

## Header: launch button and save watcher

- **Launch game** starts the game from the app. While the game runs, the app refuses to change anything.
- **Save watcher** (the dot): "Watching saves" when all is well, "Game running" while you play, "Waiting for saves"
  until the game makes its save folder, "Auto parks off" when switched off. Hover for details.
- A banner appears when another tool has changed the game files since your last change here, with **Rebuild
  league**.

## Backups, stock copies and undo

- **Game files:** the first time the app changes a file, it keeps a stock copy in
  `%APPDATA%\LeagueBuilder\originals`; every change also backs up the file first to `…\backups\game-files`.
- **Saves:** backed up to `%APPDATA%\LeagueBuilder\backups\FRAN…_<date-time>` before every write, never inside the
  game's folders. To restore one, close the game and copy the backup's `SAVE_000` and `SAVEINFO` back into the
  franchise's `FRAN…` folder.
- **Undo:** swaps undo by swapping again; anything else by removing the step from the league record, or Put back
  the stock game files.

## Your game settings (difficulty, sliders)

League Builder doesn't change these, but it helps to know where they are. Your settings (difficulty for each mode,
game style, interfaces, cameras, audio, franchise control options) live in the profile's settings save,
`<game folder>\profile\save\<profile id>\SETT…\` (`SAVE_000` + `SAVEINFO`). The game keeps three presets (Casual,
Simulation, Competitive) and edits the one you use; franchises don't keep their own copy. To use the same settings
in another install, close the game and copy **both files together** into that install's `SETT…` folder (back up
its own first).

## Command line

For testing and troubleshooting. Changes made here **aren't recorded** in league files.

```
python -m fmlib                                         # every command, with examples
python -m fmlib parks                                   # every ballpark and its number
python -m fmlib teams    "<FRAN folder>"                # a franchise's teams and home parks
python -m fmlib set-park "<FRAN folder>" <team> <park>  # one team's park in one franchise
python -m fmlib list-logos "<game folder>" stl nas      # images whose names mention those team codes
python -m fmlib list-text  "<game folder>" Redbirds     # menu text containing a word
python -m fmlib restore-stock "<game folder>"           # put back every game file the app changed
```

## Limits

- 30 Major League teams, the game's divisions and playoff format: these are built into the game program.
- Changes to a franchise only at spring training, before any games.
- The Franchise Home background colour belongs to the slot.
- Custom images (your own logos and uniforms) are Mod the Show Manager's job.
- Made for Switch version 1.0.20 on the PC port only.
