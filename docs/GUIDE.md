# League Builder user guide

Everything the app does, tab by tab, and the workflows that tie it together. For quick answers see the
[FAQ](FAQ.md); for file formats see [FORMATS.md](FORMATS.md).

- [Before you start](#before-you-start)
- [Installing and running](#installing-and-running)
- [The big idea: slots, files and saves](#the-big-idea-slots-files-and-saves)
- [Workflow: a new league](#workflow-a-new-league)
- [Workflow: between seasons](#workflow-between-seasons)
- [Workflow: custom art with a mod manager](#workflow-custom-art-with-a-mod-manager)
- [Workflow: keeping a franchise safe](#workflow-keeping-a-franchise-safe)
- [League tab](#league-tab)
- [Franchise bar](#franchise-bar)
- [Coaches tab](#coaches-tab)
- [PS5 version (FastballX)](#ps5-version-fastballx)
- [Created players tab](#created-players-tab)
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

**Windows app (recommended):** download `LeagueBuilder.exe` from the latest release and double-click it. It
opens in a window of its own, drawn by Chrome, Edge, Brave or Vivaldi (without one of those, as a page in your browser). It's
the page http://127.0.0.1:8765, reachable only from your own PC. To stop it, close the window: a minute or two later it's gone. While the game runs it stays, so that it can write a new franchise's home parks. The exe isn't code-signed, so the first time Windows may
say "Windows protected your PC": choose **More info → Run anyway**. Starting it again while it's running just
opens the app.

**From the source:** install Python 3.10 or newer (`winget install Python.Python.3.12`), then double-click
**`Run League Builder.bat`** (or run `python -m fmlib app`). No other packages are needed.

**First run:** the app opens on Settings. Set the **game folder** (your league's copy; the folder with
`game\romfs` inside) and the **game save folder** (`<game folder>\profile\save`). Press **Save settings**.

**Artwork:** `assets\banner.png` (wide, in the header) and `assets\icon.png` / `.ico` (square: header, window and
the exe's icon). With the exe, an `assets` folder next to `LeagueBuilder.exe` overrides the built-in artwork.

The app's own files (settings, league records, stock copies, backups) live in `%APPDATA%\LeagueBuilder`.
Versions before 1.0 used `%APPDATA%\ShowFranchiseManager`; it's moved over by itself.

## The big idea: slots, files and saves

Three things are worth knowing, because every feature follows from them.

1. **Teams live in slots.** The game has 154 team slots: 0–29 are the Major League teams (five per division,
   AL East first, NL West last), 35–64 Triple-A, 65–94 Double-A, 95–124 High-A, and the rest All-Star,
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
2. **League:** rename teams, pick home parks, apply logos and uniforms, set rally names and fix the broadcast.
3. **League:** move teams: realign MLB teams between divisions and leagues, swap a team with a
   minor-league club, pick each team's Triple-A, Double-A and High-A clubs and move clubs between levels.
4. **Settings → League file → Export** to keep a copy of the setup.
5. **Launch the game**, go to **Franchise → New**, pick your options and team, and let it create the franchise.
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
3. **Relocate, rename, club swaps, farm systems:** make the changes on the League tab as usual,
   including logos, uniforms, rally name and broadcast. Pick the franchise in the **franchise bar** at the top;
   it lists what would change. Press **Update franchise**.
4. **Realign:** with the franchise picked in the bar, pick the other MLB team in a team's row on the **League** tab.
5. Export the league file again, launch the game and play the new season.

Changes are refused unless the franchise is at spring training with no games played.

## Workflow: custom art with a mod manager

Custom logos, uniforms, scorebugs and stadium branding come from a mod manager; League Builder handles the league.
Both change some of the same game files, so the order matters.

### Fastball Mod Manager

[Fastball Mod Manager](https://github.com/987G/fastball-mod-manager) (FMM) puts your mods into the game files when
you press **Play** in it, and takes switched-off mods out again at the next Play.

1. **Mods first:** switch on your mods in FMM and press **Play** once, so they're in the game files, then quit the
   game. Leave roster mods off (FMM's ROSTERS screen saves into a roster mod too): the league lives in the roster
   files, and a roster mod would overwrite it.
2. **Then League Builder.** If FMM's Play changed files League Builder had changed, it notices (a banner: "N game
   files were changed by another tool") and offers **Rebuild league**. The files the other tool rewrote become the
   new base (so its mods stay), every other file goes back to stock, and your recorded changes are made again on
   top, so nothing is applied twice. Loading a league file at that point also builds on top.
3. **Whenever you change your mods in FMM,** press Play once, quit, and check League Builder for the banner.
4. Start the game from League Builder's **Launch game** or from FMM's **Play**, whichever you like, once both are
   done. FMM's **Put the game back to how it was** can also undo League Builder's changes in files they share:
   if the banner shows afterwards, press **Rebuild league**.

The league working alongside FMM hasn't been tested as widely as with Mod the Show Manager: if something looks
wrong after a Play, **Rebuild league** is the first thing to try.

### Mod the Show Manager

[Mod the Show Manager](https://github.com/elripalda/ModTheShowManager) (MTSM) writes mods when you press **Apply**.
Apply rebuilds each file it manages from stock, which wipes League Builder's changes in those files.

1. **MTSM first:** switch on your mods and Apply. Leave roster mods off. MTSM keeps mods in
   `<game folder>\mods`, so a new install needs that folder copied over.
2. **Then League Builder:** press **Rebuild league** when the banner offers it.
3. **Whenever you Apply in MTSM again,** press **Rebuild league** afterwards.

Tips for either: put custom art on teams' **original** codes and parks, so it follows them through relocations and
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

## League tab

The whole league on one page, plus an editor beside it: the MLB divisions, then each minor-league level by its own
leagues and divisions (International and Pacific Coast; Eastern, Southern and Texas; Midwest, South Atlantic and
Northwest). Each club shows its parent team's abbreviation, and clicking a team or club highlights the clubs in
that organisation. The lowest level is High-A (the Northwest, Midwest and South Atlantic league clubs; the game's
files just call it A). Every team at every level moves the same way: **drag it onto another team** and the two change places. Click a
team to edit it.

**Nothing changes until you press Apply.** Each move or edit joins a list of waiting changes at the top (click it
to see them), and the page shows the league as it will be. **Undo last** takes the latest one back, **Discard
all** clears the list, and **Apply** asks once and makes them all, in the order you made them. Making the same
swap again also takes it back. Moves that can't easily be put right ask first as you make them: realigns (players
move), a uniform set as home and road, and a uniform import. While changes are waiting, Restore stock files,
Update franchise and the league tools in
Settings ask you to apply or discard them first. If a change fails, the ones before it stay applied and the rest
stay waiting.

- **Editor** (click a team's or club's logo):
  - **Home park, City, Name, Abbreviation** (19, 19 and 4 characters). New franchises start
    with these; a franchise under way takes them between seasons. Only parks that loaded correctly in testing are
    offered, grouped as MLB, Minor league, Classic & special (Kingdome, Polo Grounds, Tokyo Dome, Field of Dreams
    and others), Negro Leagues and Spring training; parks that load something else (Oakland Coliseum,
    Create-a-Stadium, Little League venues) are hidden. **Restore all home stadiums** (above the list) puts every
    MLB team back in its usual park.
  - **Branding** (MLB teams; after Apply, shows up everywhere in the install as soon as you launch the game):
    - **Logos from:** give the team another team's logos everywhere the majors show one: main logos, City
      Connect, stats-page badge, pins, chalk logo and cap picture. Sources include every MLB team, minor-league
      club, Negro Leagues team, World Baseball Classic nation and the game's other teams. A preview shows the logo.
    - **Uniforms:** swap this team's uniforms (and the rules for when each is worn) with another MLB team's or
      minor-league club's, both ways.
    - **Uniforms from another set:** give the team a World Baseball Classic, mini battles, Negro Leagues or
      college team's uniforms (in testing). **As its home and road**: the set becomes what the team wears; its
      own uniforms stay in the menu as alternates, and its special-day uniforms (spring training, holidays) stop.
      **As alternates**: the set is added to the team's uniform menu. The team gets copies that use the set's own
      textures, so the set's team keeps its uniforms. To undo, remove the change from the list of recorded
      changes in Settings.
    - **Import a uniform** (in testing): pick `UNIFORM.TEX`, `CAPHELMET.TEX` and `PANTS.TEX` from a finished uniform
      folder (from a mod, say), name it, and choose how the team wears it: alternate, road
      alternate, home, road or batting practice. A missing cap or pants file uses the team's own. As home or road,
      the team's old one stays as an alternate. The files go to `romfs\NSW\UNIFORMS\LB` and a copy is kept in
      `%APPDATA%\LeagueBuilder\uniform-imports`, so rebuilds put them back. League files remember the import but
      not the files: on another computer, import them again.
    - **Rally name:** the "Go, ___!" line on the matchup screen, up to 24 characters
      (add `^e^` for ™). Rally names follow their teams through realigns and club swaps.
    - **Team colours:** the two colours on the scorebug, player cards and line-ups, plus the team's City Connect pair.
      They follow their teams through realigns, club swaps and farm moves by themselves; change them here, or copy another
      team's. Pick a dark first colour, since most of the game's words on it are white. Not yet seen in-game.
    - **Broadcast → Update:** announcers stop naming the team that used to be in the slot. Play-by-play goes
      generic where there's no recording of the new name; the PA uses the new name where clips exist.
  - **Branding** (clubs; in testing): **Logos from** (any source, shown wherever the club's logo appears) and
    the same uniform tools, import included. Rally names and the broadcast exist for MLB teams only.

- **An MLB team** dragged onto:
  - **Another MLB team: realign.** The two trade places in the standings. Everything goes with each team: name,
    park, logos, uniforms, broadcast, videos, players, coaches and its whole farm system (prospects included).
    The **franchise bar** decides where it happens:
    - **NEW FRANCHISE:** the game files change, so franchises created afterwards start with it. If the install
      has a franchise under way, the app warns you first, because its players wouldn't move.
    - **A franchise at spring training, before any games:** the two teams swap places in that save and in the
      game files together. Each takes its players and contracts, farm system and prospects, lineups, coaches,
      scouts, finances, draft position, free-agent lists, records and history, and plays its new place's
      schedule. If you control one of them, you keep controlling it. The save is backed up first, and checked
      afterwards. Changes still waiting in the franchise bar (say you renamed a team) are carried in at the same
      time.
  - **A minor-league club: swap.** The MLB team takes the club's name, logos (everywhere the majors
    have one), uniforms and rally name; the club becomes the MLB team in the minors with its logo, uniforms and
    park. **Rosters stay put**, as do the divisions, coaches, broadcast ids, menu videos and the club's parent
    organisation. A High-A club brings its uniforms from the High-A uniform pack. Afterwards, pick a home park
    for the MLB team (a High-A club has no ballpark in the game) and press
    Broadcast → Update in its editor.
- **A club** (Triple-A, Double-A, High-A) dragged anywhere is a **swap**: the two swap identities (name, logos,
  uniforms, park) and each roster stays where it is. Onto a club at the same level, the two organisations trade
  clubs; at another level, the two clubs trade levels; onto an MLB team, it's the club swap above. While you drag,
  the page scrolls when you hold near the top or bottom of the window.

- A club takes its name, logos, uniforms and park with it and plays in the league of the organisation it joins.
- **Each team keeps its own prospects.** Players belong to the affiliate slot, so the club's new parent's
  prospects now play for it.
- **High-A logos:** in three of the game's five logo sizes (the wide one, the small square used by the daily
  calendar, and the large square) every High-A club shows a Minor League Baseball or MLB logo instead of its own.
  The first time you apply a change, the app gives each one the club's own logo from the game's other two sizes,
  and does the same wherever a move carries one of those placeholders (a High-A club moved up, even to the
  majors). It takes about 15 seconds the first time; the files are backed up first, and Restore stock files
  puts the placeholders back until the next change.
- **High-A uniform pack** (always in): the game has no uniforms for High-A clubs, because their games
  are only simulated. The pack goes in by itself before your first change (the league is rebuilt with it
  first) and stays through Restore stock files and rebuilds. It gives all 30 a home and a road uniform (entries in the uniform list and texture
  folders `romfs\NSW\UNIFORMS\A\<club code>\HOME` and `AWAY`, each with `CAPHELMET.TEX`, `PANTS.TEX` and
  `UNIFORM.TEX`). They start as a copy of the parent team's Double-A uniforms; replace those files with your own
  art, for example from a mod. Clubs League Builder ships finished uniforms for get them
  installed instead, including extra uniforms such as alternates and batting practice caps. All 30:
  - Eugene Emeralds: home, road, green alternate, batting practice
  - Vancouver Canadians: home, road, red alternate, black alternate
  - Everett AquaSox: home, road, blue alternate, navy alternate
  - Hillsboro Hops: home, navy road, sky blue alternate
  - Tri-City Dust Devils: home, navy pinstripe road
  - Spokane Indians: home (Sp'q'n'i), grey road (Spokane)
  - Dayton Dragons: home, grey road (DAYTON), green, Gem City, orange and red alternates
  - Lake County Captains: home, grey road (LAKE COUNTY), navy and red alternates, light blue road alternate (Caps)
  - Lansing Lugnuts: home, black road
  - Fort Wayne TinCaps: home, grey road (Ft. Wayne), green alternate (THE FORT)
  - Great Lakes Loons: cream home (Loons), grey road (GREAT LAKES), green alternate, red road alternate (Great Lakes script)
  - West Michigan Whitecaps: home, grey road, light blue and navy alternates
  - Beloit Sky Carp: home, grey road (Beloit), blue and black alternates
  - Cedar Rapids Kernels: home, grey road (CEDAR RAPIDS), red alternate
  - Peoria Chiefs: home, light blue road (Peoria), red alternate
  - Quad Cities River Bandits: home (Bandits), grey road (Quad Cities), blue alternate
  - South Bend Cubs: pinstripe home, grey road (South Bend), light blue (CUBS) and royal blue alternates
  - Wisconsin Timber Rattlers: home (TIMBER RATTLERS), grey road (WISCONSIN), cream fauxback, batting practice
  - Frederick Keys: home (Keys), grey road (FREDERICK), powder blue and orange (Key City) alternates
  - Brooklyn Cyclones: home (CYCLONES), grey road (Brooklyn), royal (Brooklyn) and white (gold Cyclones) alternates
  - Greensboro Grasshoppers: home (Grasshoppers), grey road (Greensboro), black and green alternates, three extra cap kits
  - Hudson Valley Renegades: pinstripe home, grey road, navy alternate (RENEGADES throughout)
  - Jersey Shore BlueClaws: home (BlueClaws), grey road (Jersey Shore), navy and powder-vest alternates, yellow crab cap kit
  - Wilmington Blue Rocks: home (BLUE ROCKS), grey road (WILMINGTON), navy alternate (ROCKS), BR and pickaxe cap kits
  - Asheville Tourists: home (Tourists script), grey road (ASHEVILLE), seafoam alternate, teal A cap kit
  - Bowling Green Hot Rods: home (Hot Rods), grey road (Bowling Green), powder blue Sunday and white HOTRODS alternates
  - Greenville Drive: home (Drive), grey road (GREENVILLE), red (DRIVE) and Sunday green alternates
  - Hub City Spartanburgers: home (Spartanburgers), lime road (Hub City), navy burger alternate
  - Rome Emperors: home (EMPERORS), grey road (ROME), black penguin alternate, red penguin cap kit
  - Winston-Salem Dash: pinstripe home (WS), pinstripe grey road (Winston Salem)

  A folder that's already there is left alone, so to get the shipped art for a club (after an update, or to
  undo your own), delete its folder under `A` and rebuild (Settings → Rebuild
  league); your art in its folders is kept through rebuilds. A High-A club moved up wears its own uniforms.
- **Move a club to another level**: drag it onto a club at the other level: two minor-league clubs at different levels trade places,
  e.g. a Double-A club moves up to Triple-A and the Triple-A club drops to Double-A. Name, logos, colours and
  park move, and uniforms where both clubs have them. Each place keeps its players, parent team and league.
  High-A clubs have no park in the game, so a High-A club moving up plays in that place's park until you
  change it. To move a club up to the majors, drag it
  onto an MLB team.
- A new franchise uses these links from the start. A franchise under way takes them between seasons (franchise bar →
  Update franchise).

## Franchise bar

Across the top of every tab, once the game folder is set. Pick the franchise you're changing between seasons (your team and date, newest
first), or **NEW FRANCHISE** while setting up new franchises; the choice is remembered. **Refresh** looks again after you've
played or saved in the game.

- A chip says where the franchise is: **spring training, no games played: ready**, or the phase it's in (changes
  wait for spring training of the next season).
- When it's ready, the bar checks it against the league after every change you make and shows how many changes (✓ when it matches)
  there are to carry in, with **What changes** listing them (names, cities, abbreviations, parks). **Update
  franchise** writes them into the save. Players, records and history stay with their places, as in a real
  relocation.
- **Restore stock files:** every game file the app has changed goes back to stock, and the league record is
  cleared (export the league file first to keep it). Franchise saves aren't touched. Other tools' edits to the
  same files are reset too. Hover it to see how many files differ.
- With a franchise picked, a realign (on the League tab) swaps the teams inside it too. If teams were realigned in the game files
  only, the bar spots it and says so.

Each change backs the save up to `%APPDATA%\LeagueBuilder\backups` first and keeps the save's name in step with
your team.

## Coaches tab

The coaching staffs of the franchise picked in the franchise bar. Coaches live in the save, so there's nothing here
for **NEW FRANCHISE**; unlike other franchise changes, coaches can be changed at any point in the season. Close the
game before pressing Apply.

- Pick a team (yours is chosen first). Its six coaches show as cards: manager, hitting, pitching, first base and
  third base coaches, and farm director.
- **Drag a card onto another** to swap the two coaches' roles.
- **Click a card** to edit that coach: name (15 letters), number, age, experience, height (inches) and weight,
  contract (salary a year and years left), career record and playoff history, abilities and looks.
  - **Abilities:** four groups (batting, pitching, fielding and running, manager), four abilities each, each from
    −3 to +3, never the same ability twice in a group. Each group has its own list; the manager's draws on all of
    them.
  - **Edit looks…** opens a panel from the right with the 3D preview beside every looks control (Done or Esc
    closes it; it follows you to the next coach or player you click).
  - **3D preview:** the game's create-a-player head with this coach's preset face (head shape)
    and face sliders, redrawn after each change. Drag to turn, scroll to zoom, double-click to reset. It shows face
    shape only (no hair, beard or skin colour) and is close to the game, not exact: the staff screen in the game is
    the final word. It needs the game folder set in Settings; the first time takes a moment.
  - **Looks:** hair style, four facial hair styles, head shape and build, skin/hair/brow/facial hair colours, body
    scales (128 is normal) and every face slider (0–100: drag the slider or type a number; clear the number to
    leave it unset, the game's default, which is how most stock coaches are). Hair, brow and facial hair colours
    start at V 16: below that the game's palette is a strip of bright red, green and blue. Black is U 2, V 20.
  - **Real faces:** the game has a scanned face for some coaches (Dave Roberts, say) and shows that whatever the looks
    say. Editing any look switches the coach to the face made from the looks.
- **Replace with an unemployed coach…** lists the coaches out of work (most experienced first; type to find one).
  **Sign** puts them in that role: they take over the contract of the coach they replace (or the role's usual salary
  for 2 years if the role was empty), and that coach goes to the unemployed list with no contract.
- Changes wait in the bar at the top: **Undo last**, **Discard all**, **Apply**. Apply backs the save up to
  `%APPDATA%\LeagueBuilder\backups`, writes it and reads it back to check.
- If a franchise was started after a realign in an older version, its staffs and coach records can disagree; a
  note names the teams, and any Apply (or **Fix now**) puts them right.

## PS5 version (FastballX)

League Builder works with the Switch version ([Fastball](https://github.com/sam110411/fastball)) and the PS5 version
([FastballX](https://github.com/sam110411/fastballx)). In Settings, set **Game folder** to FastballX's own folder (the one with
`FastballX.exe`), not to your copy of the game. The saves folder (`game\_sd\savedata`) is found from it, and **Launch game**
opens FastballX.

| | Switch | PS5 |
|---|---|---|
| League tab: teams, logos, names, parks, broadcast, the game's own uniforms | Yes | Yes |
| League files, home parks in new franchises, Restore stock files | Yes | Yes |
| Coaches, created players, roster slots | Yes | Yes |
| High-A uniform pack | Yes | No |
| Import a uniform | Yes | Only files made for the PS5 version: jersey and pants from a `UNIFORMS25` folder, the cap from `UNIFORMS` (untested) |
| 3D head preview | Yes | After opening it once with the Switch version on the same PC |

**Your copy of the game is never changed.** FastballX's folder is made of links to it. For a change, League Builder turns the
links on the way to that file into real folders (still sharing every other file, so it takes no extra space) and puts the
changed file there. **Restore stock files** turns them back into links.

**Before you use Repair or update FastballX, press Restore stock files.** FastballX stops with an error if it finds a real folder
where it expects a link. Export your league file first, then load it again afterwards.

A league file works in both versions. On PS5, uniforms made for the Switch version are left out.

## Created players tab

Created players only. To change the rest of the league's players, use the ROSTERS screen in Fastball Mod Manager.

**Created players** (top) are player files for the game's **Import Player**; they need no saved roster. **Roster
slots** (below) are the 25 created-player slots of a roster you've saved in the game (**Roster Control → Save
Roster**); pick the roster there (newest first). **Refresh** looks again after saving or exporting in the game.

- **New player:** click an empty slot, type a first and last name, pick a position and **Male** or **Female**, and press
  **Create**. They start as the game's Create a Player makes them (look, body, stance and gear), with every rating
  at 50 and the game's three starting pitches, and can be edited straight away. No player from the game is needed.
  **Remove this new player** drops them before Apply.
- **Import:** the game has no import without the online Vault, so League Builder does it. In Create a Player,
  finish with **Free Agent Pool and Export Player**: the export is saved next to your other saves. Click an
  empty slot (or a free agent's slot to replace that player), pick the export and press **Import**. The player arrives as
  a free agent, exactly as exported.
- **Edit:** click a player for their name (15 letters), position (and SP, RP or CP for a pitcher), number, bats and throws, height (inches),
  ratings (0–125) and looks (the same controls as the Coaches tab). A typed name has no announcer call.
- **Pitches:** up to six, in order: type, velocity, control and break (ratings, 0–125; the game turns velocity into
  mph for each pitch type) and usage (a share; the pitches' usage has to add up to 100%). No gaps, and each type
  once.
- **Empty this slot:** puts a free agent's slot back to empty.
- **Created players** (at the top; these are exported players): the files the game's **Import Player** reads when you put a created
  player on a team. The game copies the export onto the team, replacing a player there, and leaves the original in
  their slot, so team copies don't change when you edit the slot later. To put an edited player on a team, edit them
  here (or in their slot and then **Export to a file**), Apply, then use Import Player in the game. Click an export
  to edit it the same way as a slot. **Export to a file** (on a slot player) saves them as a new export, named
  after them.
- **Create a player** makes a player straight into an export file, with no saved roster.
  Edit them, Apply, then use Import Player in the game.
- **Delete this player** (on a player under Created players) removes the file after keeping a copy in the backups folder. To get
  one back, copy that folder into the save folder and remove the date from the end of its name.
- A player on a team can be edited but not replaced or removed: release them to free agency in the game first.
- Changes wait in the bar at the top (**Undo last**, **Discard all**, **Apply**). Apply backs the roster up to
  `%APPDATA%\LeagueBuilder\backups`, writes it and reads it back to check. Close the game first.
- In the game, load the roster (**Settings → File Management → Load → Rosters → Saved Rosters**) to play with them, or start a franchise with it.

## Settings tab

- **Game folder** (your league's copy) and **Game exe** (found automatically; set it if Launch game can't find it).
- **Heading font:** a `.ttf`, `.otf` or `.woff` file of your own for the headings; blank uses Anton.
- **Theme:** dark, light, or colour-blind friendly (blue/orange instead of green/red, with changes also marked by
  shape).
- **Game files:** how many game files differ from stock in this install, with the list.
  - **These are stock: use this install's copies:** for when the app's stock copies came from another install
    that had mods (the list shows files you never changed here). The old copies are kept in the backups folder.
- **Home parks in new franchises:** the **game save folder**, the **automatic** switch, the watcher's status
  line, and **Apply home parks now** (writes the parks into the newest franchise, or a `FRAN…` folder you enter).
- **League file:** see below.

## League files

Every change you make in the app is recorded as you go, per game folder. **Settings → League file**:

- **Export** writes the whole setup (names, parks, logos, uniforms, rally names, broadcast fixes, club swaps,
  realignment and farm systems) to one small `.league` file, a few KB, fine to share. It holds names and
  choices only, no game data, and no custom art from mods.
- **Load a league file…** builds that league on any install of the same game version. If this install already has
  league changes, they're removed first (back to stock); otherwise it builds on top of the files as they are,
  keeping other tools' mods. Existing franchise saves aren't touched.
- **Rebuild league** keeps the files another tool rewrote as the new base, puts the rest back to stock and makes the
  recorded changes again on top. Files League Builder added (the High-A pack and your art in it) stay.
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

Backups go to `%APPDATA%\LeagueBuilder\backups` unless you pick another **Backup folder** in Settings. It has to be outside
the game and its saves. Backups you already have stay where they were; move them yourself if you want them together. If
the folder can't be reached (an unplugged drive, say), League Builder stops before changing anything. The stock copies
always stay in `%APPDATA%\LeagueBuilder\originals`.

- **Game files:** the first time the app changes a file, it keeps a stock copy in
  `%APPDATA%\LeagueBuilder\originals`; every change also backs up the file first to `…\backups\game-files`.
  The last 3 changes are kept there. **Clear old backups** in Settings deletes them all, including older ones; the stock
  copies and the backups of your saves stay.
- **Saves:** backed up to `%APPDATA%\LeagueBuilder\backups\FRAN…_<date-time>` before every write, never inside the
  game's folders. To restore one, close the game and copy the backup's `SAVE_000` and `SAVEINFO` back into the
  franchise's `FRAN…` folder.
- **Undo:** swaps undo by swapping again; anything else by removing the step from the league record, or **Restore
  stock files** in the franchise bar.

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
- Changes to a franchise only at spring training, before any games (coaches excepted).
- Team colours move with their teams (new in 1.6.0). If a screen such as Franchise Home still shows the colour of the
  team that was in that position before, the game takes it from its own program there.
- Each MLB ballpark is tied to its original team's position. On Play Now's stadium select a park's tile shows the
  logo and colour of the team now in that position (the Rockies moved to the Angels' place, so Angel Stadium's tile
  shows the Rockies on red); go by the park picture that appears once a tile is picked. The home crowd at a park
  also wears its original team's colours. Which park a team plays in isn't affected.
- The state outline next to a team's name is also tied to the position, and most minor-league clubs' states have
  none, so once teams move League Builder hides the state outlines.
- Custom images (your own logos and uniforms) are a mod manager's job (Fastball Mod Manager or Mod the Show Manager).
- Made for Switch version 1.0.20 on the PC port only.
