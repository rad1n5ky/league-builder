# File formats

Game: MLB The Show 26, Nintendo Switch version 1.0.20, on the PC port. Status tags:
**Confirmed** = tested in-game. **Mapped** = read from the files, not yet tested in-game.

## Franchise save (Confirmed)

A save slot folder `FRAN<hash>` holds:

| File | Contents |
|---|---|
| `SAVE_000` | zlib stream (`78 9C`); unpacks to 52,359,168 bytes of LE90 databases |
| `SAVEINFO` | 168 bytes: label `char[128]`, u32 Unix time, u32 0, SHA-256 of the compressed `SAVE_000` at 0x88 |

The franchise database starts at 0x12AF000 of the unpacked data; a game-state database is at 0x0. The game accepts
saves recompressed at zlib level 9 with a rewritten SHA-256.

## LE90 databases (Confirmed)

Used by the save and by `FRONTEND/STATS/*.BIN`.

```
"LE90"  u32  "[DESC]"  struct definitions...  "[DATA]"  table blocks...
struct:  char[16] name, u32 length, u32 field count, field records
field:   char[22] name, u16 index, u16 element size, u16 count, u16 total size, u16 0
block:   char[16] struct name, u32 row count, rows; a row = fields in order, then its child blocks
```

Tables have fixed sizes; edits are patched in place. Tables are located by scanning for their 16-byte name.

## Team table `D_TEAM_PROF` (154 rows, 64 bytes)

| Field | Meaning | Status |
|---|---|---|
| `CITY_NAME` [20], `TEAM_NAME` [20], `SHORT_NAME` [5] | Names (NUL-terminated, Latin-1) | Mapped |
| `LEAGUE_INX` | 0 AL, 1 NL | Mapped |
| `DIVISION_INX` | 0 AL East … 5 NL West | Mapped |
| `AUDIO_LOCATION` | City call: id from `FRONTEND/CUSTOMTEAMLOCATIONS.TDT` (1001–1339); 65535 = none | Mapped |
| `AUDIO_NAME` | Nickname call: id from `FRONTEND/CUSTOMTEAMNAMES.TDT` (2001–2400) | Mapped |
| `STADIUM_LASTGEN`, `STADIUM_NEXTGEN` | Home park number (write both) | **Confirmed** |

Rows: 0–29 MLB, 30–31 All-Stars, 32–34 classic eras, 35–64 Triple-A, 65–94 Double-A, 95–124 Single-A,
125–134 other, 135–153 colleges. `ROSTERS.BIN` holds 65535 (default) for every park; a franchise fills in park
numbers when it is created.

## Ballpark numbers (Confirmed)

A park number is the entry's position in the game program's ballpark table (`exefs/main`, 80-byte entries: folder
code, name, city, state, elevation in feet, capacity, owning team …). `tools/findparks3.py` dumps it.

| Numbers | Parks |
|---|---|
| 0–29 | MLB home parks, in team order |
| 30–39 | Fictional spring training parks |
| 40–51 | Little League world parks; amateur and college parks (48 = Charles Schwab Field Omaha) |
| 54–59 | Shibe Park, Crosley Field, Forbes Field, Sportsman's Park, Polo Grounds, Griffith Stadium |
| 60–67 | Old Yankee Stadium, Shea, Metrodome, Old Miami, Old Atlanta, Old Texas, **Kingdome (66)**, Alameda County Coliseum |
| 68–71 | Field of Dreams, Bristol Motor Speedway, Tokyo Dome, Estadio Hiram Bithorn |
| 72–82 | Negro Leagues parks (79 = Rickwood Field) |
| 83–118 | Minor-league parks (111–118 are unused expansion placeholders) |
| 155–184 | Create-a-Stadium slots |

119–154 are Road to the Show scene sets and the "Custom" placeholder, not ballparks.
