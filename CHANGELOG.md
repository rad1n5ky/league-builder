# Changelog

Versions: the major number changes when league files or backups from an older version can no longer be read,
the minor number for new features or content, the patch number for fixes and art corrections.

## 1.6.0

- **PS5 version ([FastballX](https://github.com/sam110411/fastballx)):** pick FastballX's folder as the game folder and League
  Builder finds the rest. The League tab, Coaches, Created players, home parks and league files all work with it. Your own copy
  of the game is never changed: League Builder changes files in FastballX's folder only. Before FastballX's Repair or an update,
  press **Restore stock files**. Not included for PS5: the High-A uniform pack and uniforms made for the Switch version (its
  uniform art has other sizes). Import Player works in the PS5 game; **the League tab isn't tested there yet.**
  FastballX being set up again while changes are in, and mods from other tools in the same install, are handled.
- **Team colours move with their teams:** the scorebug, player cards and line-ups follow realigns, club swaps and farm moves,
  City Connect colours included. Pick your own for any team, or copy another team's, in the League tab's editor. A league made
  with an older version gets its colours with its next move or **Rebuild league**. Not yet tested in-game.
- **A window of its own, and no more black one:** League Builder opens like a normal program and stops by itself a minute or
  two after you close it.
- **New icon:** a baseball on blue, white and green.
- Fixed: starting League Builder twice on Windows could leave two copies running.
- Fixed: looks edited for a coach the game has a real, scanned face for didn't show. Editing any look now switches the
  coach to the face made from the looks. If you edited one before, change any look once more.
- Fixed: on the PS5 version, an imported uniform's jersey and pants went into a folder the game doesn't draw them from.
- Fixed: the 3D head preview showed the wrong base face for many male players and coaches.
- Hair, brow and facial hair colours start at V 16, where the game's palette stops being bright red, green and blue.
- Fixed: only the latest backup of game files was kept instead of the last 3 (since 1.5.1).

## 1.5.1

- Fixed: backups of game files piled up without limit (a heavily edited league could reach 100 GB). Each action now makes one
  backup instead of one per step, and only the last 3 are kept. Backups of saves, rosters and players are all kept.
  Settings shows the space used, with **Clear old backups**.

## 1.5.0

- **New player** in the Created players tab: click an empty slot, type a name, pick a position and male or female, and
  press **Create**. No trip through the game's Create a Player, and nothing needed from it: they start with the
  game's own look, body, stance and gear, every rating at 50 and three pitches. Edit them before Apply.
- **Create a player:** make a player straight into an export file, without a saved roster, for the game's
  Import Player.
- **Fixed the 3D head preview:** female players showed a male head, and some male players showed a female one (since 1.4.0).
- **Delete** an exported player from the Created players tab. A copy is kept in League Builder's backups.
- **Pitcher role** (SP, RP or CP) in the Created players tab, and all four fielding reactions (forward, back, right, left)
  instead of left alone. A position player changed to a pitcher used to show no position in the game (since 1.4.0):
  open them and pick a role.
- **Backup folder** in Settings: choose where backups are saved, with a button that opens the folder. Blank keeps them in
  League Builder's own folder. If the chosen folder can't be reached, nothing is changed.
- The Players tab is now called **Created players**: it edits created players only, not the full rosters.
- Fixed: editing a value in the Coaches or Created players tab closed the open section and lost your place. Sections stay
  as you left them and Tab moves to the next box.
- Fixed: the pitch listed as Slow curve is now **Sweeping curve**, the game's name for it.
- Fixed: `tools/findtext.py` failed to start.
- Fixed: on a first run, with no game folder set yet, part of the page didn't finish loading.

## 1.4.0

- **Coaches tab:** edit the six coaches of every Major League staff in a franchise save: name, number, age,
  experience, height and weight, contract, career record, abilities (four groups of four, −3 to +3, all named) and looks (hair,
  facial hair, colours, body and every face slider). Drag one role onto another to swap them, and **Replace** a
  coach with one of the unemployed coaches; the coach they replace goes to the unemployed list and they take over that
  contract. Changes wait for Apply; the save is backed up first and checked after writing. Works at any point in
  the season, with the game closed.
- **Players tab:** the game's 25 created-player slots in a saved roster (Roster Control → Save Roster). Import a
  player exported from the game's Create a Player (there's no import in the game without the online Vault), edit
  name, position, number, bats and throws, height, ratings and looks, or empty a slot. Changes wait for Apply; the
  roster is backed up first and checked after writing. Load the roster in the game to play with them.
  Exported players can be edited too, and any created player can be **exported to a file**: the game's **Import
  Player** reads those files to put a copy of them on a team. A **Pitches** section edits a pitcher's six pitches
  (type, velocity, control, break, usage).
- **Looks editor** in a panel that slides in from the right (**Edit looks…** in the Coaches and Players tabs), with
  face sliders as sliders and a **3D head preview** beside them: the game's own create-a-player head with its preset
  face and face sliders applied, redrawn as you edit. Turn it, zoom it. Face shape only (no hair, beard
  or skin colour yet), and close to the game rather than exact. The head model is read with Fastball Mod Manager's
  model reader (MIT, included); the face shapes' packed format was worked out for League Builder.
- **Docs:** custom art with Fastball Mod Manager as well as Mod the Show Manager.
- **Fix:** realigning two teams in the game files moved their coaching staffs but not the coaches' own team records,
  so a franchise started afterwards had staffs and coaches that disagreed (for example the Tacoma and Eugene staffs
  after a realign with Seattle). Realign now moves both. The Coaches tab spots franchises with the old mismatch and
  fixes them on Apply (or **Fix now**).

## 1.3.0

First public release.

- **League tab:** every change is queued and applied together with one Apply (Undo last, Discard all). Drag a team
  or club onto another to swap or realign. Full club names, league logos behind each level.
- **Between seasons:** carry relocations, renames, club swaps and farm-system changes into a franchise under way,
  and realign two teams inside it.
- **Relocation swap** between an MLB team and a minor-league club (identities trade places, rosters stay).
- **Move a minor-league club to another level**, trading places with a club there.
- **High-A uniform pack**, always in: finished home and road uniforms for all 30 High-A clubs (the game has none),
  most with alternates and extra caps, numbers in the game's own sets.
- **High-A logos** where the game shows a placeholder (daily calendar and others), made from each club's own logo.
- **Minor-league club editor:** another team's logos or uniforms, a uniform set (World Baseball Classic, mini
  battles, Negro Leagues, college), name and home park.
- **Import your own uniform** (.TEX set) for any team or club, as home, road, an alternate or batting practice.
- **"Go, ___!" rally names** of any length up to 24 characters, following teams through realigns.
- Works alongside Mod the Show Manager: spots when its Apply resets the files and rebuilds the league on top.
