# FAQ

Short answers; the [user guide](GUIDE.md) has the details.

## Getting started

**What does League Builder do?**
It sets up the league for MLB The Show 26 franchise mode: relocate and rename teams, change home parks, logos,
uniforms, rally names and the broadcast, realign divisions, choose farm systems, and swap MLB teams with
minor-league clubs. You can save a setup as a league file, and carry changes into a franchise between seasons.

**Which versions of the game does it work with?**
The Nintendo Switch version 1.0.20, running on the PC port (Fastball / mlbts-native). The PS5 version on FastballX works too, see the [guide](GUIDE.md#ps5-version-fastballx). Not the PlayStation, Xbox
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
Not in League Builder. Use a mod manager (Fastball Mod Manager or Mod the Show Manager) for custom art, then press
**Rebuild league** here if League Builder asks (see the [guide](GUIDE.md#workflow-custom-art-with-a-mod-manager)).

**Do the announcers say the new team name?**
Press **Broadcast → Update** after relocating. Play-by-play goes generic where the game has no recording of the
new name; the PA uses the new name where clips exist.

**After a club swap, the MLB team plays in the old team's park.**
Minor-league clubs don't have a Major League park, so the slot's usual park stays until you pick one in the editor.

**The daily calendar shows a Minor League Baseball logo for Eugene, Vancouver and the other High-A clubs.**
That's the game's placeholder: it has no small logos for High-A clubs. The app replaces them with each club's own
logo (taken from the game's larger logos) the first time you apply a change on the League tab.

**Where do High-A clubs' uniforms come from?**
The game has none (Vancouver, Eugene, Everett and so on are only simulated), so League Builder always installs its
High-A uniform pack: every High-A club gets finished home and road uniforms, most with alternates and extra caps
(the [user guide](GUIDE.md) lists them), and brings them when it moves up. Replace any of them with your own art.

**Can I rename or rebrand a minor-league club on its own?**
Yes for the name, home park, and another team's logos or uniforms: click the club's logo on the League tab. A new
logo of your own comes from a mod manager. Clubs can also change organisation (League tab) or trade identities with
an MLB team (club swap).

## Realign and farm systems

**When I realigned, a minor-league club moved to another organisation. Is that right?**
Yes. A team's farm system goes with it, so its Triple-A, Double-A and High-A clubs follow it to its new place.

**Do prospects move when I change a farm system?**
No. Each organisation keeps its own prospects; the club's name, logos, uniforms and park move. Realigning moves
whole clubs, prospects included.

**Can I move a minor-league club up or down a level?**
Yes. On the League tab, drag the club onto a club at the other level: the two trade levels, say Double-A
Frisco up to Triple-A and Triple-A Round Rock down. To bring a club up to the majors, drag it onto an MLB team
(or the team onto it): the two swap. Press **Apply** at the top to make the changes.

**Can I add teams or change the number of divisions or the playoff format?**
No. 30 teams, six divisions and the playoff format are built into the game program.

**A moved team still shows the old team's colours.**
Since 1.6.0 the colours on the scorebug, player cards and line-ups move with the team. For a league made with an older
version, press **Rebuild league** in Settings once (or make any other move). If only the Franchise Home background is
wrong, that one may belong to the slot.

**A moved team's park has the old team's colours in the crowd, and the wrong logo on stadium select.**
Each MLB ballpark is tied to its original team's position in the game program. The home crowd wears that team's
colours, and Play Now's stadium select shows the logo of whichever team is in that position now (Angel Stadium's tile
shows the Rockies if they moved there). Pick by the park picture that appears after choosing a tile. A team's home
games are still played in its own park. Neither can be changed.

## Franchises

**Can I change a franchise that's already under way?**
Yes, between seasons: at spring training, before any games. Make the changes as usual, then press **Update
franchise** in the franchise bar at the top. To realign, pick the franchise in the bar, then pick the
drag one team onto the other on the League tab and press **Apply**. See the [guide](GUIDE.md#workflow-between-seasons).

**Why only at spring training?**
That's when the new season is empty and last season is in the history tables. Changing teams mid-season would
leave the standings and schedule half one way and half the other.

**I realigned but the franchise's teams didn't move.**
The swap went to the game files only (NEW FRANCHISE picked in the franchise bar). Remove that realign step in
Settings → League file, then realign again with the franchise picked in the bar.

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

**My mod manager wiped my league.**
Mod managers write whole game files, so League Builder's changes in a file a mod touches are lost: after Fastball
Mod Manager's Play (once, after changing mods) or Mod the Show Manager's Apply, press **Rebuild league** (the banner
offers it).

**Mod the Show Manager's Apply wiped my league.**
Expected: Apply rewrites each pack its mods touch from stock, even a mod that changes one image (a Seattle pin
rewrites the whole pins pack). Press **Rebuild league** (the banner offers it) after every Apply.

**I pointed Mod the Show Manager at the new install and my mods are gone.**
MTSM keeps mods in `<game folder>\mods`. Copy that folder from the old install.

**Settings says game files differ from stock, but this install is fresh.**
The app's stock copies came from an install that had mods. If this install really is untouched, use **These are
stock: use this install's copies** under the file list.

**Can I undo something?**
Swaps (uniforms, realign, club swaps) undo by swapping again. Anything else: remove the step in Settings → League
file, or press **Restore stock files** in the franchise bar.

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
