# FAQ

Short answers; the [user guide](GUIDE.md) has the details.

## Getting started

**What does League Builder do?**
It sets up the league for MLB The Show 26 franchise mode: relocate and rename teams, change home parks, logos,
uniforms, rally names and the broadcast, realign divisions, choose farm systems, and swap MLB teams with
minor-league clubs. You can save a setup as a league file, and carry changes into a franchise between seasons.

**Which versions of the game does it work with?**
The Nintendo Switch version 1.0.20, running on the PC port (Fastball / mlbts-native). Not the PlayStation, Xbox
or Switch console games, and not other versions.

**Do I need Python or anything else installed?**
Not with `LeagueBuilder.exe`. From the source you need Python 3.10 or newer and nothing else.

**Windows says "Windows protected your PC". Is that normal?**
Yes. The exe isn't code-signed. Choose **More info → Run anyway**.

**Why does it open in my browser? Is it online?**
The app is a small server on your own PC (127.0.0.1:8765) shown in your browser. It never connects to the
internet and refuses requests from other sites. Keep its window open while you use it.

**It says it's already running.**
Starting it a second time just opens the one that's running.

**Why do I need a separate copy of the game?**
Logos, uniforms, rally names and the broadcast are read from the install every time the game runs, in every mode.
A separate copy keeps your league's changes out of your everyday game.

## Teams, parks and branding

**I set home parks but my new franchise has the usual parks.**
The game resets parks when it creates a franchise. With the game save folder set and automatic home parks on,
the app writes them in as soon as you quit the game after creating the franchise. Check the watcher dot in the
header, or press Settings → **Apply home parks now**.

**Why isn't the Oakland Coliseum (or a Create-a-Stadium park) in the list?**
Only parks that loaded correctly as a home park in testing are listed. The Coliseum loads Field of Dreams instead,
and Create-a-Stadium parks load an empty field, so they're hidden.

**I changed logos but the app still shows the old ones.**
Refresh the page (F5).

**Can I use my own logo images?**
Not in League Builder. Use Mod the Show Manager for custom art, then press **Rebuild league** here (see the
[guide](GUIDE.md#workflow-custom-art-with-mod-the-show-manager)).

**Do the announcers say the new team name?**
Press **Broadcast → Update** after relocating. Play-by-play goes generic where the game has no recording of the
new name; the PA uses the new name where clips exist.

**After a club swap, the MLB team plays in the old team's park.**
Minor-league clubs don't have a Major League park, so the slot's usual park stays until you pick one in the editor.

**Can I rename or rebrand a minor-league club on its own?**
Not in League Builder; Mod the Show Manager covers custom rebrands. Clubs can change organisation (Farm systems)
or trade identities with an MLB team (club swap).

## Realign and farm systems

**When I realigned, a minor-league club moved to another organisation. Is that right?**
Yes. A team's farm system goes with it, so its Triple-A, Double-A and Single-A clubs follow it to its new place.

**Do prospects move when I change a farm system?**
No. Each organisation keeps its own prospects; the club's name, logos, uniforms and park move. Realigning moves
whole clubs, prospects included.

**Can I add teams or change the number of divisions or the playoff format?**
No. 30 teams, six divisions and the playoff format are built into the game program.

**The Franchise Home background colour didn't change.**
It belongs to the slot, not the team, and can't be changed.

## Franchises

**Can I change a franchise that's already under way?**
Yes, between seasons: at spring training, before any games. Make the changes as usual, then use the **Franchise**
tab (Update franchise, or Swap in franchise to realign). See the [guide](GUIDE.md#workflow-between-seasons).

**Why only at spring training?**
That's when the new season is empty and last season is in the history tables. Changing teams mid-season would
leave the standings and schedule half one way and half the other.

**Should I use the Realign tab or the Franchise tab?**
Realign tab for new franchises; Franchise tab for a franchise under way. The Realign tab only changes the game
files, so a running franchise's players wouldn't move.

**What happens to a team's history when it relocates?**
It keeps it, as in a real relocation. When teams realign, each takes its history, players, contracts, staff,
finances and draft position to its new place.

**I control a team that I realigned. Do I still control it?**
Yes, your control follows the team.

**Will changing the install mess up my other franchises?**
Logos, uniforms and broadcast changes show up in every franchise in that install straight away. Keep one league
per install, freeze it during a season, and make changes at spring training.

**How do I start fresh?**
Close the game and delete the franchise's `FRAN…` folder in the save folder (keep a copy if you might want it back),
or delete it in the game.

**How do I restore a save backup?**
Close the game and copy `SAVE_000` and `SAVEINFO` from `%APPDATA%\LeagueBuilder\backups\FRAN…_<date-time>` back
into the franchise's `FRAN…` folder.

**During a season I keep seeing "end of the Texas League first half".**
That's the game. Some minor leagues play split seasons, and it announces the end of the first half for your
Double-A club's league.

## League files and other tools

**What's in a league file? Can I share it?**
Names and choices only (a few KB), no game data or custom art, so it's fine to share. Anyone with the same game
version can load it.

**Mod the Show Manager's Apply wiped my league.**
Expected: Apply rebuilds the files it manages from stock. Press **Rebuild league** (the banner offers it).

**I pointed Mod the Show Manager at the new install and my mods are gone.**
MTSM keeps mods in `<game folder>\mods`. Copy that folder from the old install.

**Settings says game files differ from stock, but this install is fresh.**
The app's stock copies came from an install that had mods. If this install really is untouched, use **These are
stock: use this install's copies** under the file list.

**Can I undo something?**
Swaps (uniforms, realign, club swaps) undo by swapping again. Anything else: remove the step in Settings → League
file, or put back the stock game files.

## Settings and the rest

**Where are my difficulty and other game settings?**
In the profile's settings save, `<game folder>\profile\save\<profile id>\SETT…`, not in franchises. To use the same
settings in another install, close the game and copy its `SAVE_000` and `SAVEINFO` together.

**Where does the app keep its files?**
`%APPDATA%\LeagueBuilder`: settings, league records, stock copies and backups.

**The game updated. Is it safe?**
Wait for an app update before changing anything; the app is made for version 1.0.20.

**Where do I report a problem?**
In the repository's Issues, with what you did and what you saw. Security problems go through **Security → Report a
vulnerability** instead (see [SECURITY.md](../SECURITY.md)).
