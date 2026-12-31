# File formats

**PS5 version:** saves differ only in the label. `SAVEINFO` (168 bytes) is split into `TITLE` (the label with its final zero)
and `META` (the SHA-256 of `SAVE_000`). They lie directly in `game\_sd\savedata`. Game files keep their names, with
`PS5/` for `NSW/` and `.PS5_EN` for `.NSW_EN`. Texture packs are `TX12PS5`: the same table, images stored uncompressed, and
blocks in 256-byte tiles (4x4 blocks of 16 bytes, tile after tile in rows; inside a tile the block number is y0 y1 x0 x1, lowest
bit first). The logos are the very same BC7 blocks as on Switch. `FILELIST_PS5.BIN` lists every file: count, longest name,
then name, size and a carriage return, sorted. The rest of this page is the Switch version.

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
| `CITY_NAME` [20], `TEAM_NAME` [20], `SHORT_NAME` [5] | Names (NUL-terminated, Latin-1); shown on scoreboard, broadcast graphics and menus | **Confirmed** |
| `LEAGUE_INX`, `DIVISION_INX`, `TEAM_INX` | League, division and slot. **The game ignores them**: a team's division comes from its slot (0–4 AL East … 25–29 NL West), in saves and roster files alike, so realignment moves teams between slots | **Confirmed** |
| `AUDIO_LOCATION` | City call: id from `FRONTEND/CUSTOMTEAMLOCATIONS.TDT` (1001–1339); 65535 = none | Mapped |
| `AUDIO_NAME` | Nickname call: id from `FRONTEND/CUSTOMTEAMNAMES.TDT` (2001–2400) | Mapped |
| `CUSTOM_TYPE`, `YEAR_EDITED` | 0 and 65535 on every stock team. `CUSTOM_TYPE` 1 makes the game use the custom-team audio pieces but also blanks the logos, so it isn't used | **Confirmed** |
| `STADIUM_LASTGEN`, `STADIUM_NEXTGEN` | Home park number (write both) | **Confirmed** |

Rows: 0–29 MLB, 30–31 All-Stars, 32–34 classic eras, 35–64 Triple-A, 65–94 Double-A, 95–124 High-A,
125–134 other, 135–153 colleges. 65535 in a park field means "the slot's own park". A new franchise copies names
and abbreviations from `ROSTERS.BIN` but **resets every park** to the slot's own, so parks are written into the
save after creation (Confirmed).

## Roster files `FRONTEND/STATS/ROSTERS.BIN`, `_INJ`, `_LIVE` (Confirmed)

Three copies (the game picks one by roster option); the app keeps them in step. Per team row (154):
`D_TEAM_PROF`, its child `D_TEAM_COLORS` (all zeros for MLB teams), `D_TEAM_STATS` (last season),
`D_COACH_STAFF`, and `D_ROSTER_HLPR` (`PLAYER_NUMS`: 95 × u32 player numbers, 1-based) with child `D_LINEUP`
(5 rows). Players are in `PLAYERS*.BIN` `PLR_PROFS`; byte 0 of `SIGNED_PACK` is the player's team slot.
Minor leaguers belong to their club's slot, not to the parent team.

## Farm systems (Confirmed)

A franchise save's `D_AFFILIATIONS` (one row: `AAA_AFFILIATES`, `AA_AFFILIATES`, `A_AFFILIATES`, 30 bytes each)
gives each MLB slot its minor-league slots. It isn't in any data file: the game program writes the same links
into every new franchise (`farm.AFFILIATES`). So a club joins another organisation by moving its identity (name,
park, colours, logos, uniforms) to that organisation's affiliate slot; the prospects stay in the slot.
Realignment moves whole clubs, prospects included.
A club that moves keeps its park: an unset park (65535) is pinned to the slot's default first (since 1.3).

## Franchise season cycle (Mapped from saves)

`D_GAME_OPTIONS.MODESTATE` 2 = spring training (also a brand-new franchise), 4 = regular season, 7 = postseason,
9 = offseason. At spring training the season tables (`D_TEAM_STATS`, `D_SEASON_INFO` and its children) are empty
and last season is in `D_PREV_TEAM_STAT`, `D_TEAM_RECORD` and the career tables. `D_SCHEDULE_DATA` is the same
slot-keyed template every season (identical in a new franchise and at the next spring training); the game clears
the results rather than building a new schedule. `D_AFFILIATIONS` and `D_TEAM_PROF` are never changed by the game
during the offseason. Team colours (`D_TEAM_COLORS`) are filled in by the game at creation, by slot; the roster
files leave them blank. A new franchise resolves an unset park (65535) to the slot's default park
(`parks.DEFAULT_PARKS`: MLB slot n → park n, minor-league slots → the game's minor-league parks 83–105).

## Franchise tables tied to team slots (Mapped from saves)

Moving a team between slots inside a franchise (realign between seasons) means moving all of these; a player's
number in the roster lists is their row in the 3,335-row `D_PLR_PROFILE` plus one.

| Kind | Tables |
|---|---|
| One row per slot (154), with child tables | `D_TEAM_PROF` (+`D_TEAM_COLORS`; LEAGUE/DIVISION/TEAM_INX stay), `D_TEAM_STATS`, `D_ROSTER_HLPR` (+`D_LINEUP`; `PLAYER_NUMS` = 190 u16 player numbers), `D_COACH_STAFF` |
| One row per slot 0–94 | `D_SEASON_INFO` (+`D_SEASON_RECORD`, `D_SEASON_SCORES`, `D_SEAS_PIT_INFO`) |
| One row per MLB team (30) | `D_PREV_TEAM_STAT`, `D_DRAFTPICKLIST`, `D_TEAM_NEEDS`, `D_SCOUT_INFO` |
| 20 rows per MLB team, team-major | `D_TEAM_RECORD` (row 0 = current season, 1 = last season, …) |
| One block of 150 per MLB team | `D_FREE_AGENTS` (under a 30-row container of the same name) |
| Arrays of 30, one value per team | `D_STRATEGIES` (budget, bank, cash flow, …; `PENALTIES` 10 and `BGT_TRANSACTIONS` 7 per team), `D_TEAM_ACHIEV` (`NUM_ACHIEVMENTS` 11 per team), `D_FRANCHISERANKS`, `D_ROSTERCHANGES` (15 per team), `D_AMATUER_PLAYER` (per prospect, each team's view) |
| Team number stored as a value | `D_PLR_PROFILE.SIGNED_PACK` byte 0 (255 = free agent), `D_SCOUT.TEAM`, `D_SCOUT_INFO.TEAM`, `D_POM_STRUCT.TEAM`, `D_COACH_PROF.TEAM`, `D_COACH_DATA.LAST_TEAM`, `D_COACH_CT_OFFER.TEAM`, `D_CONTRACT_OFFER.TEAM`, `D_OFFSEASON_PD.PREV_ORG`, `D_CAREER_STATS.ORG`, `D_PLAYER_TRANS.TEAM`, `D_TRADE_TRANS.TEAM1/2`, `D_PLAYOFF_ROUND.TEAM1/TEAM2/WINNER`, `D_ALL_STAR_INFO.HOST`, `D_DRAFT_DATA.DRAFT_ORDER/COMP_PICKS/PPI_PICKS`, `D_SEASON_NEWS.*_WINNER/LOSER` |
| Your team | `D_GAME_OPTIONS.CURRENTTEAM`, `VIEWEDORG`, `HOMETEAM`, `AWAYTEAM`; `USER_TEAM_FLAGS` bit n = slot n |

Not moved (team-independent or not decoded): `D_PLYR_CONTRACT`, `D_DRAFT_PICKS`, `D_CAREER_AWARDS`,
`D_MATCHUP_STATS`, `D_TRANSACTION`. The save's name (`SAVEINFO` label) starts with your team's nickname.

## Coaches (Mapped from saves)

In the franchise part of the save. Coaches use the same tables in `PLAYERS*.BIN` / `ROSTERS*.BIN` before a
franchise starts (`D_COACH_PROF` in the players file, `D_COACH_STAFF` in the rosters file, so a realign must move
both: before 1.4.0 it moved only the staffs).

| Table | Rows | Notes |
|---|---|---|
| `D_COACH_PROF` | 720 × 91 bytes | Row index = `COACH_NUM`. `TEAM` u16 slot, 65535 = unemployed (then `SALARY_VAL` and `YRS_REMAINING` are 0). Names 16 bytes each (15 letters). `HEIGHT` inches, `WEIGHT` u16. Career `CAREER_WINS/LOSSES`, `PLAYOFF_APP`, `DIV_SERIES_VIC`, `CHAMP_SERIES_VIC`, `WRLD_SERIES_VIC`. Children `D_PLAYER_ACC` (86) and `D_PLAYER_APP` (241, the players' appearance block: face sliders are `APPEAR_VALUES` 34–171, 0–100, 255 = unset) |
| `D_COACH_STAFF` | 154 × 13 bytes | Per slot: `COACH_NUMS` = 6 u16, each `COACH_NUM + 1` (0 = empty), in order manager, hitting, pitching, first base, third base, farm director. Special teams (All-Stars, Futures) borrow other teams' coaches |
| `D_COACH_DATA` | 720 | `LAST_TEAM` (65535 throughout in saves seen) |

Abilities: `{BATTING,PITCHING,MISC,MANAGER}_ATTR[4]` ability ids and `_MODS[4]` signed modifiers (−3…+3, never 0).
Ids seen: batting 5, 6, 7, 8, 9, 59, 60; pitching 24, 25, 28, 31, 57, 58, 61, 62; misc 11, 12, 13, 15, 16, 17, 22,
63; the manager group draws on all of them. No coach repeats an id within a group. Names, from the staff screen (it shows
the coach's own group in stored order: manager → MANAGER, hitting → BATTING, pitching → PITCHING, base coaches →
MISC): 5 Clutch, 6 Bunting, 7 Drag Bunting, 8 Plate Vision, 9 Plate Discipline, 59 Power, 60 Contact; 24 Stamina,
25 Pitching Clutch, 28 HR/9, 31 Control, 57 Velocity, 58 Break, 61 H/9, 62 K/9; 11 Durability, 12 Speed,
13 Stealing, 15 Arm Strength, 16 Arm Accuracy, 17 Fielding, 22 Blocking, 63 Reaction. The ids aren't `D_PLAYER_ATTS` field order.

## Saved rosters and created players (Mapped from saves)

A saved roster (`ROST…` slot) and an exported player (`CPLY…` slot, from Create a Player's **Free Agent Pool and
Export Player**) use the franchise save's container: `SAVE_000` is zlib-compressed, `SAVEINFO` 0x88–0xA8 is the
SHA-256 of it. A roster is one LE90 database (about 12.6 MB unpacked, the whole league: players, coaches, teams,
uniforms); an export is one small database holding one player.

- `D_PLR_PROFILE` has 3,335 rows; **rows 3310–3334 are the 25 created-player slots**, filled in order. An empty
  slot has blank names and name ids 65535. A typed name has name id 65533. `DATABASE_INDEX` = the row.
- A player is their profile row (89 bytes, with child blocks `D_PLYR_CONTRACT`, `D_PLYR_ANIMS`, `D_PLYR_AUDIO`,
  `D_PLYR_FLAGS`, `D_QUIRKS`, `D_STANCE_DATA`: 261 bytes in all), plus one row each of `D_PLAYER_ACC`,
  `D_PLAYER_APP` (same layout as coaches'), `D_PLAYER_ATTS`, `D_PLAYER_STATS`, `D_PITCHER_STATS`,
  `D_CAREER_TOTALS`, and 28 rows of `D_CAREER_STATS` (each with a `D_CAREER_AWARDS` block). An export's rows are
  byte for byte the roster's rows for that player. `D_PROG_ATTRS` (295 bytes) isn't in an export; created players
  all have the same row.
- An export's `SAVEINFO`: label (128 bytes, the player's name or what was typed), Unix time at 0x80, hash at
  0x88. The folder name is `CPLY00000000` plus 8 hex digits; League Builder picks them at random for new exports.
  The game's **Import Player** copies an export onto a team, taking over an existing player's row.
- Ratings: the game shows `D_PLAYER_ATTS`. Created players also carry `D_PROG_ATTRS` (`INIT_VALUES` 59 bytes,
  `CURR_VALUES` 59 floats), entry k mirroring the ATTS field `RANK`+k (to `POP_TIME`) and then `STAMINA`.. on;
  League Builder keeps both in step.
- Packed fields (positions from Fastball Mod Manager, MIT): `UNSIGNED_PACK` (7 × u32 read as one number) bits 9–15
  height in inches, 23–24 bats (R, L, S), 128–134 and 135–141 jersey number; `SIGNED_PACK` byte 0 the team (255 =
  free agent), bits 21–23 the pitcher role (0 SP, 1 RP, 2 CP; 3–5 on position players, 7 on created ones; a pitcher
  with 7 shows no position), bit 30 throws left.
- `REACTION_TIME` is the game's Reaction Left; `REACTION_RIGHT`, `REACTION_FORWARD` and `REACTION_BACK` are the others.

## The create-a-player head (Mapped)

`AND/CREATEPLAYER/CREATEPLAYERHEAD_2017.MOD` + `.0.MOD`, read with Fastball Mod Manager's model reader
(`fmlib/fmm_models`, MIT). Meshes: head01 (two parts), allTeeth, allEyeLashes, eyes, insideMouth. `STRG BSHP` names
335 blendshapes: the face sliders and 169 preset faces (Black1–23, Latin1–30, Asian1–12, White, White2–50,
Female1–54, in that order; `HEAD_SHAPE` picks one).

Blendshapes are the layout's `Blendshapes` buffer (stride 1), bit-packed per mesh:
- Mesh record (VOIDDRBL): +0x10 u16 = blendshape count + 1; +0x18 u32 = offset of the component table from the
  record; +0x60 u16 per blendshape = its number in `STRG BSHP`.
- The mesh's Blendshapes stream record: from +8, one 20-byte entry per blendshape: u16 6, u16 bits per moved vertex,
  u32 X, u32 0, u32 end (byte offset in the buffer; each entry starts where the last ended, the first at the
  stream's first byte), u32. Twelve bytes after the entries: 48 bytes per blendshape, 6 × (vertex count, its bit
  length), one per level of detail, full detail first.
- Component table: 16-byte records (f32 scale, i32 bias, u16 width, u16 bit offset, f32 0); entry X uses records
  X..X+4 = x, y, z delta, vertex index, occlusion. Each moved vertex is a `bits`-bit little-endian field;
  component = (field >> offset & mask) + bias, deltas × scale.
- The eyes have no blendshapes (joints move them).

## Profile settings `SETT…` (Mapped)

`profile\save\<id>\SETT…\SAVE_000` + `SAVEINFO` (label "Settings"), 17 KB unpacked, magic `LE56` with the LE90
layout. `D_CSTM_SETTINGS`: 30 presets (rows 0–2 Casual, Simulation, Competitive), each with child
`D_USER_SETTINGS` (222 fields: difficulty per mode, game balance, interfaces, views, audio…) and `D_FRANOPTIONS`
(franchise control). Franchises don't keep their own settings. The pair copies between installs unchanged.

## Ballpark numbers (Confirmed)

A park number is the entry's position in the game program's ballpark table (`exefs/main`, 80-byte entries: folder
code, name, city, state, elevation in feet, capacity, owning team …). `tools/findparks.py` dumps it. Parks that failed in-game testing (amateur and Little League parks, Alameda County Coliseum, MiLB expansion placeholders, Create-a-Stadium slots) and duplicates are hidden in the app.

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

## Commentary (`NSW/AUDIO/*.SKX`, `.TBL`, `.KEY`)

`PXP` is play-by-play and colour (81,005 samples), `PA` the public-address announcer (25,257). The `.SKX` holds
the audio; the `.KEY` (XML, Windows-1252) lists every sample as
`<SAMPLEFILE value="N" script="what is said">folder\file.wav</SAMPLEFILE>`; the `.TBL` (`STBL`) has the sample
count at +8, the sector size (u16) at +0x18 and one 6-byte record per sample from +0x64: u32 sector, u16 kind.
Kind `0x0100` is a pause whose u32 is milliseconds. After the records comes a table of per-sample flags (16 bytes
each in PXP, 4 in PA) that describes when a line may be used, not the audio, and is left alone.

Team lines carry the team's slot in the file name (`PBP_InOrder_24a.wav`, `PA_TeamUpNext_24.wav`). Custom-team
pieces are keyed by the ids in `CUSTOMTEAMLOCATIONS.TDT` / `CUSTOMTEAMNAMES.TDT` (`PBP_Intro_VisTeam_DDArea_1116`
"It's Nashville", `PBP_DDStandAloneNickname_2211` "the Stars"). PA also has complete sets for some nicknames
(`_119` is "the Stars"). The game only uses the custom pieces when `CUSTOM_TYPE` is 1, which also blanks the logos,
so `fix-calls` instead points the old team's records at those clips, at generic lines, or at a short pause.

Team audio numbers use an older team order than the slots. Slots 10–16 and 19–21 differ:

| Slot | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 19 | 20 | 21 |
|---|---|---|---|---|---|---|---|---|---|---|
| Audio number | 21 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 19 | 20 |

## Logos `NSW/UI/ART/TEXTURES/LOGO1–5.TEX` (Confirmed)

TX12NSW packs, one 0x140-byte entry per image, named `logo<N><family>_<code>` (`logo2_sea`, `logo2aaa_dur`,
`logo2ngl_ant`; families `aaa`, `aa`, `a`, `ngl`, `uni`, `wbc`, `hs`, `ms`). Bytes 0x60–0x13F describe the image:
width and height at +0x64, raw size at +0xD0, data size at +0xD4, data offset at +0x134, format at +0x13C
(0x16 = BC7). Giving a team another logo copies that description; images from another pack are appended and
pointed to. Minor-league logos are named after their slot's stock abbreviation.

The image data is an LZ4 block holding BC7 in the Switch's block-linear layout (16-byte blocks in 512-byte GOBs,
block height from the image height). `fmlib/texdecode.py` decodes it for the app's pages.

## Other team files (Confirmed)

- **Team codes in image names**: the logo packs use `cws` for the White Sox, but the cap insignia files
  (`TEAMBRANDING_3/4.TEX`, `cap_left_chw`, `cap_right_chw`) use `chw`; `logos.ALIASES` lists such names so
  club swaps, "Logos from" and realigns reach them.
- **Rally names**: `COMMON.NSW_EN`, section hash `0x80657B75`, 30 strings in slot order (`^e^` is ™). The file is
  `IFF0ASSH`: file size at 0x0C, section count at 0x20, a table of 16-byte entries from 0x30 (hash, then the
  section's file offset as u64 at +8), then the sections back to back: `VOIDASS0`, hash, payload size, payload.
  The rally payload is a 0x28-byte header (count at +0), 8-byte string offsets from the payload start, and the
  zero-ended strings, padded to 16 bytes. Since 1.3 the section is rebuilt for any name length (up to 24 bytes)
  and the later sections' offsets and the file size are updated; rebuilding with the same names gives back the
  identical file.
- **Uniform textures**: `NSW/UNIFORMS/<uniform_path>/<ASSET>/` with `CAPHELMET.TEX` (cap, helmet, helmet
  letters and numbers), `PANTS.TEX` (pants, socks) and `UNIFORM.TEX` (jersey, sleeves, t-shirt, long sleeves,
  letters, numbers, jacket; colour and normal maps). `uniform_path` and `assetname` (home, away, alt1, copa…) come
  from each `MLBUNIS.JSON` entry. The PS5 version draws the jersey and pants from `PS5/UNIFORMS25/<same path>` (another
  jersey layout, with the lettering in `chestdecal-color`) and only the cap from `PS5/UNIFORMS`. Triple-A paths are `AAA/<CODE>`, Double-A `AA/<CODE>`; the game has none for
  High-A. The High-A pack adds `A/<CODE>` home and away entries (new ids after the highest) and folders,
  recorded as added files so restoring stock removes them.
- **Shipped uniform art** (`fmlib/data/singlea/<CODE>/<FOLDER>/<FILE>.unipatch`, made by `tools/make_unipatch.py`):
  per changed entry, its description (0x60-0x13F) and all its image data; applied by appending the data and
  pointing the entry at it (`fmlib/unipatch.py`). `uniforms.json` lists extra uniforms (e.g. `alth`, unitype 1,
  started from the home set). Textures are written by `fmlib/texwrite.py` (BC1/BC3/BC7 mode 6/RGBA8, every mip
  level, LZ4); a chunk-0-only entry holds every level.
- **Uniforms**: `FRONTEND/UNIFORMS/MLBUNIS.JSON` (`gameid`) and `MLBUNIRULES.JSON` (`teamid`) are keyed by slot.
- **Ballpark pictures**: `STADIUMSELECT.TEX` and `STADIUMLOGOS.TEX` name their images after the park code, which for
  MLB parks is the team code (COL, LAA). They belong to the park, so realigning leaves them alone (before 1.3.0's fix,
  realigning crossed them: picking Angel Stadium showed Coors).
- **Videos and bat weights**: `CROSS/MOVIES/{BACKGROUND,PRESENTATION,SCOREBAR}/…_<CODE>.BK2` and
  `NSW/OBJECTS/BATWEIGHTS/BATWEIGHT_<CODE>.TEX` (codes as in the game, `WSH` for Washington).
- **Team colours**: `NSW/UI/GAMECOLORS.NSW` (`PS5/UI/GAMECOLORS.PS5`), 4,032 bytes, 227 rows of 16 bytes from 0x18C: first
  colour RGBA, second colour RGBA, 4 flag bytes (the last is 1 when the first colour is dark), u32 (1 when the second is).
  Rows 0-153 go by team slot, 154-183 are the 30 MLB slots' City Connect colours, shown with a uniform of `unitype` 2.
  The in-game screens ask for these by slot. Whether the Franchise Home background uses them isn't confirmed.
- **State icons**: `NSW/UI/ART/TEXTURES/TEAMBRANDING_2.TEX`, `stateicon_<state>` (19 states, 128x128 BC7). The game
  picks one by slot (no data field), several slots share one, so League Builder blanks them all once teams move
  (all-zero BC7 blocks are the reserved mode: transparent).
- **Pins** (`PINS.TEX`, `TEAMBRANDING_1.TEX`, `pin_<code>`): the gold pin of the selected team on the team select wheel.

## League files (`.league`; `.showleague` before 1.0)

JSON: `format` (1), `name`, `app`, `game`, `exported`, `complete`, and `steps`, the app's own changes in order
(`teams`, `branding`, `realign`, `farm`), each with the slot numbers it touched and a readable `label`. Loading
one restores stock files and replays the steps.
