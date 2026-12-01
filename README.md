# Show Franchise Manager

A free, fan-made companion tool for **MLB The Show 26 franchise mode** on the PC port of the Nintendo Switch
version. It edits your own franchise saves so you can relocate teams, move them to any ballpark in the game and
change how the broadcast calls them, and it will show your franchise in offline dashboards.

> **Early development (v0.1).** A local app that runs in your browser, plus a small command line. A packaged Windows app comes later.

## What works

| Feature | Status |
|---|---|
| Read and verify franchise saves (checksum, backup, safe rewrite) | Working |
| List teams with their league, division and home park | Working |
| Move a team to any ballpark (including classic parks such as the Kingdome) | **Tested in-game** |
| Rename teams (city, name, abbreviation), change league and division | Built, not yet tested in-game |
| Broadcast city and nickname calls | Mapped, not yet tested in-game |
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

Every write first copies the save folder to `<FRAN folder>_backups\`. To undo, copy a backup back.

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
