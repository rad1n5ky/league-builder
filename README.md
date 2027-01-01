# rad1n5ky's League Builder

A free, fan-made league tool for **MLB The Show 26 franchise mode** on the PC ports of the Nintendo Switch and PS5
versions.

- **Relocate teams:** name, city, abbreviation, home park (including classic parks such as the Kingdome), logos,
  uniforms, "Go, ___!" rally name and broadcast.
- **Swap an MLB team with a minor-league club**, say the Cardinals and the Nashville Sounds.
- **Realign** teams between divisions and leagues, with their players and farm systems.
- **Choose farm systems:** every team's Triple-A, Double-A and High-A clubs.
- **League files:** save the whole setup to one small, shareable file and rebuild it on any install.
- **Between seasons:** carry relocations, club swaps, farm systems and realignment into a franchise already under way.
- **Coaches:** edit any MLB coaching staff in a franchise (names, contracts, records, abilities, looks), swap roles
  and sign unemployed coaches.
- **Created players:** edit the game's created-player slots and exported players (ratings, pitches, looks), and
  import or export them, the way the online Vault would.
- **3D face preview** of a coach's or created player's looks, read from the game's own head model.
- **Works alongside a mod manager** (Fastball Mod Manager or Mod the Show Manager) for custom art.

It changes the game's own roster and presentation files (backed up first, with a one-click return to stock), and
writes to saves only for what you ask: a new franchise's home parks, between-seasons changes, coaches, and created
players in a saved roster or an exported player (each backed up first).

> **Version 1.6.** A Windows app that opens in its own window (one exe, nothing to install; or run it from the source), plus a
> small command line.

## Documentation

- **[User guide](docs/GUIDE.md):** every feature, tab by tab, and the workflows: a new league, between seasons,
  custom art with a mod manager, and keeping a franchise safe.
- **[FAQ](docs/FAQ.md):** quick answers to common questions.
- **[File formats](docs/FORMATS.md):** what the app reads and writes, for the curious and for other tool makers.

## Requirements

- MLB The Show 26 for Nintendo Switch, **version 1.0.20**, dumped from your own copy and running on the PC port
  ([Fastball / mlbts-native](https://github.com/sam110411/fastball)).
  The PS5 version on [FastballX](https://github.com/sam110411/fastballx) works too, but isn't tested in-game yet
  (see the [guide](docs/GUIDE.md#ps5-version-fastballx)).
- Windows. The exe needs nothing else; from the source, Python 3.10 or newer and no other packages.
- **A separate copy of the game for each league.** Logos, uniforms and the broadcast change in every mode of the
  install the app points at.

## Quick start

1. Copy the game to its own folder for this league.
2. Download `LeagueBuilder.exe` from the latest release and run it (Windows may say "Windows protected your PC":
   **More info → Run anyway**). From the source, run `Run League Builder.bat`. To stop it, close its window.
3. In **Settings**, set the **game folder** (your copy) and the **game save folder** (`…\profile\save` inside it).
4. Set up the league on the **League** tab, then **Settings → League file → Export**.
5. Launch the game, **Franchise → New**, create the franchise, then **quit the game**.
   The app writes the home parks into the new franchise as soon as the game closes.
6. Launch again and play. Between seasons, pick it in the **franchise bar** at the top: it shows what's changed
   and carries it in with **Update franchise**, and a realign swaps teams inside it.

Full walkthroughs are in the [user guide](docs/GUIDE.md).

## What works

| Feature | Where | Status |
|---|---|---|
| Rename teams (city, name, abbreviation) | MLB | **Tested in-game** (scoreboard, graphics, menus) |
| Home parks, including classic parks such as the Kingdome (only parks that passed testing are listed) | MLB | **Tested in-game** |
| Home parks set automatically in each new franchise | Settings | **Tested in-game** |
| Another team's logos (logos, badge, pins, chalk, cap picture) | League → editor | **Tested in-game** |
| A minor-league club: another team's logos, uniforms or a uniform set; name and home park | League → editor (click the club's logo) | New in 1.3.0; not yet tested in-game |
| Another team's uniforms (swapped both ways) | League → editor | **Tested in-game** |
| Uniforms from a World Baseball Classic, mini battles, Negro Leagues or college set, as a team's home and road or as alternates | League → editor | New in 1.3.0; not yet tested in-game |
| Import your own uniform (.TEX set) for any team or club, as home, road, an alternate or batting practice | League → editor | New in 1.3.0; not yet tested in-game |
| Team colours (scorebug, player cards, line-ups; City Connect too): move with their teams, or pick your own | League → editor | New in 1.6.0; not yet tested in-game |
| "Go, ___!" rally name on the matchup screen | League → editor | **Tested in-game**; any length up to 24 characters and following teams through realigns is new in 1.3.0, not yet tested in-game |
| Announcers stop naming the old team | League → editor | **Tested in-game** (play-by-play goes generic; PA uses the new name where clips exist) |
| Realign: swap two MLB teams between divisions and leagues; name, park, branding, videos, broadcast, players, coaches and the whole farm system move with each team | League | **Tested in-game** (standings, schedule, rosters, logos, uniforms, farm systems). Stadium select tiles and crowd colours stay with the slot |
| Farm systems: each team's Triple-A, Double-A and High-A clubs; clubs take their name, logos, uniforms and park, each team keeps its prospects | League | **Tested in-game** |
| Move a minor-league club to another level (pick a club from another level in a team's farm system; the two trade places) | League | New in 1.3.0. **Tested in-game** (Albuquerque ↔ Reading: both clubs at their new levels with the right parent teams) |
| High-A uniform pack (always in): finished home and road uniforms for all 30 High-A clubs (the game has none), most with alternates and extra caps; replace any with your own art | League | New in 1.3.0. **Tested in-game** (Eugene and Vancouver, including alternates and extra caps) |
| League files: export the whole setup and rebuild it on any install | Settings | **Tested in-game** (export, back to stock, load, new franchise) |
| Team logos throughout the app, read from your install | Everywhere | Working |
| Relocation swap with a minor-league club (e.g. the Cardinals become the Nashville Sounds and the Sounds' Triple-A slot becomes St. Louis): names, logos (the MLB slot gets the club's logo everywhere the majors have one), uniforms, park and rally name swap; rosters, broadcast ids, videos and the club's parent stay put | League | **Tested in-game** |
| Between seasons: relocate, rename, club swaps and farm-system changes carried into a franchise under way | Franchise bar | **Tested in-game** (rename and park in a franchise at spring training) |
| Between seasons: realign two teams in a franchise under way (players, contracts, farm systems, staff, finances, draft, history) | League | **Tested in-game** (Mariners ↔ Diamondbacks: standings, logos, farm systems, budget and contracts, control of your team, save and reload). Stadium select tiles and crowd colours stay with the slot |
| Coaches: edit the six coaches of any MLB staff in a franchise (name, number, contract, career record, abilities, looks and face sliders), swap roles, sign unemployed coaches | Coaches | New in 1.4.0. **Tested in-game** (Mariners staff: edits and role changes on the staff screen; all 23 abilities named from it) |
| Players: the 25 created-player slots of a saved roster; import players exported from the game's Create a Player, edit name, position, number, bats/throws, height, ratings and looks, empty a slot | Created players | New in 1.4.0. **Tested in-game** (imported player and edited ratings in a loaded roster) |
| New player: make a created player in an empty slot without the game's Create a Player (male or female, as the game starts them, with ratings 50; in a roster slot or straight to an export file) | Created players | New in 1.5.0. **Tested in-game** (male and female: made with no saved roster, imported onto teams and played in a game; one made in a roster slot found in free agents) |
| Exported players: edit them, or export a slot player, for the game's Import Player to put on a team | Created players | New in 1.4.0. **Tested in-game** (an export made here, imported onto a team with its ratings and hair) |
| Pitches: a pitcher's six pitches (type, velocity, control, break, usage) | Created players | New in 1.4.0. **Tested in-game** (three changed pitch types and their usage on the player card) |
| 3D face preview: the game's create-a-player head with the preset face and face sliders (face shape only; no hair, beard or skin colour) | Coaches, Created players → Edit looks | New in 1.4.0; close to the game, not exact (slider strength checked against in-game screenshots) |
| Themes: dark, light, colour-blind friendly | Settings | Working |
| Packaged Windows app (`LeagueBuilder.exe`) in its own window, built by GitHub | Releases; every push on the Actions tab | Working (GitHub runs the tests and starts the exe before handing it over) |
| Restore stock files | Franchise bar | Working |
| Works alongside a mod manager: spots when its Apply or Play rewrites game files and rebuilds the league on top | Every tab (banner), Settings | **Tested in-game** with Mod the Show Manager (menus, uniforms and stadium branding with a full league); Fastball Mod Manager not yet tested with a full league |

## How it works

A new franchise copies its teams from the game's roster files (`FRONTEND/STATS/ROSTERS*.BIN`, the same "LE90"
database format the saves use), so names, realignment and farm systems are written there before the franchise
exists. Divisions and farm-system links belong to a team's slot, so realigning and choosing farm clubs move teams
between slots. Logos, uniforms, rally names, broadcast and videos live in the game's shared files and are swapped
or repointed in place. Home parks are the one thing the game resets when it creates a franchise, so the app writes
them into the new save afterwards (recompressed, with its checksum rewritten). Between seasons, the same team
details go into a franchise's own team table, and realigning moves every slot-keyed table in the save. Details in
[docs/FORMATS.md](docs/FORMATS.md).

## Safety

- Automatic backup before every write, and a stock copy of every game file the app changes.
- Saves are only rewritten if they recompress and read back correctly, and only franchises that haven't played
  a game yet are changed automatically. Between-seasons changes are refused unless the franchise is at spring
  training with no games played.
- Nothing is written while the game is running.
- See [SECURITY.md](SECURITY.md) for what the app can reach and how to report a problem.

## Changes and credits

What's new in each version: [CHANGELOG.md](CHANGELOG.md). Credits: [CREDITS.md](CREDITS.md).

## Legal

This is an unofficial, non-commercial fan project. It is not affiliated with, endorsed or sponsored by Sony
Interactive Entertainment, San Diego Studio, Major League Baseball, the MLB Players Association or any team.
MLB The Show and all team, ballpark and league names and logos belong to their owners. **No game files, saves or game code are included or distributed.** The High-A uniform pack ships fan-made uniform art,
some of it built on the game's own uniform textures; club names, logos and wordmarks belong to the clubs and to
Minor League Baseball. You must own the game and use files dumped from your own copy.

Licensed under the [GNU GPL v3](LICENSE).
