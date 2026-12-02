"""Commentary for a relocated team: make the announcers stop naming the old team.

The game's speech lives in NSW/AUDIO/<bank>.SKX (all the clips back to back, several GB), with two small
files next to it:

  <bank>.KEY  XML, one <SAMPLEFILE value="N" script="what is said">folder\\file.wav</SAMPLEFILE> per sample.
  <bank>.TBL  "STBL": sample count at +8, then from +0x64 one 6-byte record per sample (u32 sector, u16 kind).
              Kind 0x0100 is a pause (the u32 is milliseconds); anything else is a clip in the SKX.
              After the records comes a table of per-sample flags, which is left alone.

The commentary code asks for samples by number, so pointing a sample's record at another sample's audio makes
the game say the other line in its place. Only the .TBL changes; the .SKX is never touched.

For an MLB slot this plans, for every line that names the old team:
  1. the same line with the new name, if the bank has one (PA has whole sets for some nicknames),
  2. a name clip for the stitched-together pieces (team name, nickname, intros, scores),
  3. a generic version of the line from the same folder (no team named),
  4. otherwise a short pause.
Lines about the ballpark ("back here at Busch Stadium") are left alone: they belong to the park, not the team.
"""
from __future__ import annotations

import difflib
import html
import os
import re
import struct

AUDIO_DIR = ("NSW", "AUDIO")
BANKS = ("PXP", "PXP_RF", "PXP_MILB", "PA", "PA_BEN")   # broadcast booths and the two PA announcers
# (PA_BEN is the second ballpark announcer: same sample list as PA, used at some parks)
PAUSE = 0x0100
REC = 6

# Slot -> (city names, nicknames). Slots 0-29 as in D_TEAM_PROF.
MLB = [
    (["Baltimore"], ["Orioles", "Oriole", "O's"]),
    (["Boston"], ["Red Sox"]),
    (["New York", "the Bronx"], ["Yankees", "Yankee", "Yanks"]),
    (["Tampa Bay", "Tampa"], ["Rays"]),
    (["Toronto"], ["Blue Jays", "Jays"]),
    (["Chicago"], ["White Sox", "Sox"]),
    (["Cleveland"], ["Guardians"]),
    (["Detroit"], ["Tigers"]),
    (["Kansas City", "KC"], ["Royals"]),
    (["Minnesota"], ["Twins"]),
    (["Houston"], ["Astros"]),
    (["Los Angeles", "Anaheim", "LA"], ["Angels", "Halos"]),
    (["Oakland", "Sacramento"], ["Athletics", "A's"]),
    (["Seattle"], ["Mariners", "M's"]),
    (["Texas"], ["Rangers"]),
    (["Atlanta"], ["Braves"]),
    (["Miami"], ["Marlins", "Fish"]),
    (["New York"], ["Mets"]),
    (["Philadelphia", "Philly"], ["Phillies", "Phils"]),
    (["Washington"], ["Nationals", "Nats"]),
    (["Chicago"], ["Cubs", "Cubbies"]),
    (["Cincinnati"], ["Reds"]),
    (["Milwaukee"], ["Brewers", "Brew Crew"]),
    (["Pittsburgh"], ["Pirates", "Bucs"]),
    (["St. Louis", "Saint Louis"], ["Cardinals", "Cardinal", "Cards", "Redbirds"]),
    (["Arizona"], ["Diamondbacks", "D-backs", "Dbacks"]),
    (["Colorado"], ["Rockies", "Rox"]),
    (["Los Angeles", "LA"], ["Dodgers"]),
    (["San Diego"], ["Padres", "Friars"]),
    (["San Francisco"], ["Giants"]),
]
# Other names that mark a line as being about some team, so it can't stand in as a generic line.
OTHER = """All-Stars|All Stars|Futures|National League|American League|NL|AL|Leaguers|Stars|Bronx|Queens|
Southsiders|Northsiders|Tribe|Crew|Rocks|Snakes|Buccos|Bombers|Cavs|Tiger|Angel|Dodger|Ray|Twin|Brewer|Pirate|
Aces|Akron|Albuquerque|Altoona|Amarillo|AquaSox|Arkansas|Asheville|Aviators|Barons|Bats|Baysox|Beasts|Beavers|
Bees|Beloit|Biloxi|Binghamton|Birmingham|Biscuits|Bisons|Blue Rocks|Blue Wahoos|BlueClaws|Bobcats|Boomers|
Bowling Green|Brooklyn|Bruins|Buffalo|Bulldogs|Bulls|Canadians|Captains|Cavaliers|Cedar Rapids|Charlotte|
Chattanooga|Chesapeake|Chiefs|Chihuahuas|Clemson|Clingstones|Clippers|Columbus|Comets|Commodores|Corpus Christi|
Curve|Cyclones|Dayton|Demon Deacons|Dragons|Drillers|Durham|Dust Devils|Eagles|El Paso|Emeralds|Emperors|Erie|
Eugene|Everett|Fightin Phils|Fisher Cats|Florida|Flying Squirrels|Fort Wayne|Frederick|Fresno|Frisco|Gamecocks|
Gators|Grasshoppers|Greensboro|Greenville|Groundbreakers|Gwinnett|Gwinnet|Harrisburg|Hartford|Hillsboro|Hooks|
Hot Rods|Hub City|Hudson Valley|Indianapolis|Indians|Iowa|IronPigs|Isotopes|Jacksonville|Jersey Shore|
Jumbo Shrimp|Kernels|Knights|Knoxville|LSU|Lake County|Lansing|Las Vegas|Lehigh Valley|Longhorns|Lookouts|
Loons|Louisville|Lugnuts|Memphis|Michigan|Midland|Missions|Montgomery|Mud Hens|Nashville|Naturals|Navy|
New Hampshire|Norfolk|North Carolina|Oklahoma City|Omaha|Oregon|Patriots|Pensacola|Peoria|Portland|
Quad Cities|RailRiders|Rainiers|Razorbacks|Reading|Red Wings|Renegades|Reno|Richmond|River Bandits|River Cats|
Rochester|RockHounds|Rocket City|Rome|RoughRiders|Round Rock|RubberDucks|Rumble Ponies|Saints|Salt Lake|
San Antonio|Scranton|Sea Dogs|SeaWolves|Seminoles|Senators|Shuckers|Sky Carp|Smokies|Sod Poodles|Somerset|
Sounds|South Bend|South Carolina|Space Cowboys|Spartanburgers|Spokane|Springfield|St. Paul|Stanford|
Storm Chasers|Stripers|Sugar Land|Syracuse|TCU|Tacoma|Tar Heels|Tennessee|Tides|Timber Rattlers|TinCaps|
Titans|Toledo|Tourists|Trash Pandas|Travelers|Tri-City|Tulsa|UCLA|Vancouver|Vanderbilt|Virginia|Volunteers|
Wake Forest|West Michigan|Whitecaps|Wichita|Wilmington|Wind Surge|Winston-Salem|Wisconsin|Wolverines|
Worcester|Yard Goats|Palm Beach|Express|Wahoos""".replace("\n", "").split("|")

MLB_CODES = ["BAL", "BOS", "NYY", "TB", "TOR", "CWS", "CLE", "DET", "KC", "MIN", "HOU", "LAA", "OAK", "SEA", "TEX",
             "ATL", "MIA", "NYM", "PHI", "WSH", "CHC", "CIN", "MIL", "PIT", "STL", "ARI", "COL", "LAD", "SD", "SF"]

# Folders whose lines are never changed: player names, history chatter, park lines, custom-team pieces.
SKIP_FOLDERS = re.compile(r"player names|\\nlb\\|legends|player specific|diamond[ _]dynasty|showdown|dd team|custom teams|"
                          r"stadium|welcome|inning return|cp first|cp last", re.I)
PARK_LINE = re.compile(r"\b(here|back) (in|at)\b|\bstadium\b|\bballpark\b|\bpark\b", re.I)


def _words(names):
    return re.compile(r"(?<![\w'])(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
                      + r")(?:'s|')?(?![\w'])", re.I)


ALL_TEAM_WORDS = _words([w for c, n in MLB for w in c + n] + OTHER)


def audio_ids(bank: "Bank") -> dict[int, int]:
    """Team slot -> the number the commentary files use for that team. The audio keeps an older team order
    (e.g. Houston is 21, Washington 16), so it's worked out from the lines that name each team."""
    if getattr(bank, "_aids", None) is not None:
        return bank._aids
    rxs = [_words(n) for _, n in MLB]
    votes: dict[int, dict[int, int]] = {}
    for _, _, f, sc in bank.samples:
        if not sc:
            continue
        hit = [i for i, rx in enumerate(rxs) if rx.search(sc)]
        if len(hit) != 1:
            continue
        for m in re.finditer(r"(?<=_)0*(\d{1,2})(?=[a-d]?[_.])", f):
            n = int(m.group(1))
            if n < 30:
                votes.setdefault(hit[0], {}).setdefault(n, 0)
                votes[hit[0]][n] += 1
    bank._aids = {slot: max(v, key=v.get) for slot, v in votes.items()}
    for slot in range(30):
        bank._aids.setdefault(slot, slot)
    return bank._aids


class Bank:
    def __init__(self, folder: str, name: str):
        self.name = name
        self.key_path = os.path.join(folder, name + ".KEY")
        self.tbl_path = os.path.join(folder, name + ".TBL")
        with open(self.key_path, "rb") as f:
            text = f.read().decode("cp1252", "replace")
        self.samples = []                       # (index, folder, file, script)
        for v, attrs, p in re.findall(r'<SAMPLEFILE value="(\d+)"([^>]*)>([^<]*)</SAMPLEFILE>', text):
            m = re.search(r'script="([^"]*)"', attrs)
            folder_, _, file_ = html.unescape(p).rpartition("\\")
            self.samples.append((int(v), folder_, file_, html.unescape(m.group(1)) if m else ""))
        with open(self.tbl_path, "rb") as f:
            self.t = bytearray(f.read())
        if self.t[:4] != b"STBL":
            raise ValueError(f"{self.tbl_path}: not an STBL table")
        self.count = struct.unpack_from("<I", self.t, 8)[0]
        if self.count != len(self.samples) or 0x64 + self.count * REC > len(self.t):
            raise ValueError(f"{name}: .KEY and .TBL don't match (different game versions?)")
        self.by_folder: dict[str, list] = {}
        for s in self.samples:
            self.by_folder.setdefault(s[1].lower(), []).append(s)

    def record(self, i: int) -> bytes:
        return bytes(self.t[0x64 + i * REC:0x64 + (i + 1) * REC])

    def is_clip(self, i: int) -> bool:
        return struct.unpack_from("<H", self.t, 0x64 + i * REC + 4)[0] != PAUSE

    def point(self, dst: int, src: int | None, pause_ms: int = 250) -> None:
        """Make sample dst play sample src's audio (None: a pause)."""
        rec = self.record(src) if src is not None else struct.pack("<IH", pause_ms, PAUSE)
        self.t[0x64 + dst * REC:0x64 + (dst + 1) * REC] = rec

    def save(self) -> None:
        tmp = self.tbl_path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(self.t)
        os.replace(tmp, self.tbl_path)

    def find(self, pattern: str, folder: str | None = None) -> int | None:
        rx = re.compile(pattern, re.I)
        pool = self.by_folder.get(folder.lower(), []) if folder else self.samples
        for v, _, file_, _ in pool:
            if rx.search(file_) and self.is_clip(v):
                return v
        return None


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9' ]", " ", s.lower()).split())


COMMON_CAPS = {"I", "I'm", "I'll", "I've", "I'd", "Jon:", "Chris:", "Boog", "Singy", "MLB", "OK", "Okay"}


def _names_someone(sc: str) -> bool:
    """True if a line has a capitalised word mid-sentence (a player, team or place), so it isn't generic."""
    toks = sc.replace("...", " ").split()
    for prev, tok in zip(toks, toks[1:]):
        if tok[:1].isupper() and tok not in COMMON_CAPS and not prev.endswith((".", "!", "?", ":")):
            return True
    return False


def _female(file_: str) -> bool:
    return bool(re.search(r"_F\d?\.wav$|_F1|_FF2|_FM2|_MF2", file_, re.I))


def _voice(folder: str) -> str:
    """BS (play-by-play), CS (colour), combos and PA all sound different; never mix them."""
    return "voice:" + folder.split("\\")[0].lower()


def plan(bank: Bank, slot: int, new_city: str, new_name: str, loc_id: int | None, name_id: int | None):
    """[(sample, replacement sample or None for a pause, how)] for the lines naming MLB team `slot`."""
    cities, nicks = MLB[slot]
    aid = audio_ids(bank)[slot]                 # the number this team's lines are filed under
    ours, city_rx, nick_rx = _words(cities + nicks), _words(cities), _words(nicks)
    full = re.compile(r"(?:the )?(?:" + "|".join(re.escape(c) for c in cities) + r")\s+(?:"
                      + "|".join(re.escape(n) for n in nicks) + r")", re.I)
    our_file = re.compile(rf"(?:^|[_\-\s])(?:0*{aid}|{MLB_CODES[slot]})(?=$|[_.\-]|[a-d]?[_.])", re.I)
    nick_in_file = re.compile(r"_(?:" + "|".join(re.escape(n.replace(" ", "")) for n in nicks if len(n) > 4)
                              + r")(?=[_.])", re.I)
    other_team_file = re.compile(rf"_(?!0*{aid}(?=[_.a-d]))\d{{2,3}}[a-d]?(?=[_.])|_[A-Z]{{2,3}}(?=[_.])")
    other_city = re.compile(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)?) (?:" + "|".join(re.escape(n) for n in nicks) + r")\b")
    own_city_tail = {c.split()[-1] for c in cities} | {"The", "the", "And", "These", "Now", "For"}

    # Name pieces for the new identity, from the custom-team clips the game already has.
    def dd(pattern, n):
        return bank.find(pattern.format(n)) if n else None
    nick = dd(r"DDStandAloneNickname_{}\.wav$", name_id)
    vis_name, home_name = dd(r"VisTeam_DDName_{}\.wav$", name_id), dd(r"HomeTeam_DDName_{}\.wav$", name_id)
    vis_loc, home_loc = dd(r"VisTeam_DDArea_{}\.wav$", loc_id), dd(r"HomeTeam_DDArea_{}\.wav$", loc_id)

    new_words = [w for w in (new_name, new_city) if w]
    nw = _words(new_words) if new_words else None
    ok_words = {w.lower() for w in new_words}

    def names_only_new(sc2):
        """Names the new team and no other team (so not 'All-Stars' or 'Nashville Sounds')."""
        if not (nw and nw.search(sc2)):
            return False
        for m_ in list(ALL_TEAM_WORDS.finditer(sc2)) + list(nw.finditer(sc2)):
            if m_.group(1).lower() not in ok_words:
                return False
        rest = nw.sub(" ", sc2)
        return not ALL_TEAM_WORDS.search(rest) and not re.search(r"All-|NL |AL ", sc2)
    clean = {}                                  # (folder or voice, script) -> sample naming the new team
    if nw:
        for v, f, file_, sc in bank.samples:
            if sc and names_only_new(sc) and bank.is_clip(v):
                clean.setdefault((f.lower(), _norm(sc)), v)
                clean.setdefault((_voice(f), _norm(sc)), v)

    out = []
    for v, folder, file_, sc in bank.samples:
        if not sc or not ours.search(sc) or SKIP_FOLDERS.search(folder) or PARK_LINE.search(sc):
            continue
        if not (our_file.search(file_) or full.search(sc) or nick_in_file.search(file_)
                or (nick_rx.search(sc) and not other_team_file.search(file_))
                or "network" in folder.lower()):
            continue                            # a line for some other team or moment that happens to match
        m = other_city.search(sc)
        if m and m.group(1) not in own_city_tail and not any(m.group(1).endswith(c) for c in cities):
            continue                            # e.g. "Springfield Cardinals": an affiliate, not us
        fl, voice = folder.lower(), _voice(folder)
        target = ours.sub(" ", full.sub(" ", sc)).split()
        rep, how = None, "pause"

        # 1. the same line with the new name in this folder, a similar line naming the new team in this folder
        #    (PA has whole sets for some nicknames), or the same line anywhere in the same voice
        variants = []
        for whole in ([f"the {new_name}"] if new_name else []) + ([new_city] if new_city else []):
            cand = city_rx.sub(new_city or new_name, full.sub(whole, sc))
            variants.append(_norm(nick_rx.sub(new_name or new_city, cand)))
        rep = next((clean[(fl, c)] for c in variants if (fl, c) in clean), None)
        if rep is not None:
            how = "same line, new name"
        if rep is None and nw:
            best, score = None, 0.0
            for v2, _, f2, sc2 in bank.by_folder.get(fl, []):
                if sc2 and names_only_new(sc2) and bank.is_clip(v2) and _female(f2) == _female(file_):
                    r = difflib.SequenceMatcher(None, target, nw.sub(" ", sc2).split()).ratio()
                    if r > score:
                        best, score = v2, r
            if best is not None and score >= 0.4:
                rep, how = best, f"similar line, new name ({score:.2f})"
        if rep is None:
            rep = next((clean[(voice, c)] for c in variants if (voice, c) in clean), None)
            if rep is not None:
                how = "same line, new name"

        # 2. stitched name pieces and scores (play-by-play voice only: that's where the name clips are)
        if rep is None and voice == "voice:bs":
            if re.search(r"stitch - team\\(team location|team name|team nicknames|so stitch)", fl):
                rep, how = nick or vis_loc, "name piece"
            elif (mm := re.search(r"SPIntro_Lead_(\d+)\.wav$", file_, re.I)):
                rep, how = bank.find(rf"SPIntro_Pt2_{mm.group(1)}\.wav$"), "pitcher's name alone"
            elif fl.endswith("game intros\\team 1"):
                rep, how = vis_name or vis_loc, "intro"
            elif fl.endswith("game intros\\team 2"):
                rep, how = home_name or home_loc, "intro"
            elif (mm := re.search(rf"TSLeadScore_{aid:02d}_(\d+)", file_, re.I)):
                rep, how = bank.find(rf"PBP_LeadingScore_0*{int(mm.group(1))}\.wav$"), "score"
            elif (mm := re.search(rf"TSTrailScore_{aid:02d}_(\d+)", file_, re.I)):
                rep, how = bank.find(rf"PBP_TrailingScore_0*{int(mm.group(1))}\.wav$"), "score"
            if rep is None:
                how = "pause"

        # 3. a generic line from the same folder
        if rep is None:
            best, score = None, 0.0
            for v2, _, f2, sc2 in bank.by_folder.get(fl, []):
                if not sc2 or ALL_TEAM_WORDS.search(sc2) or _female(f2) != _female(file_) or not bank.is_clip(v2) \
                        or _names_someone(sc2):
                    continue
                r = difflib.SequenceMatcher(None, target, sc2.split()).ratio()
                if r > score:
                    best, score = v2, r
            if best is not None and score >= 0.45:
                rep, how = best, f"generic line ({score:.2f})"

        out.append((v, rep, how))
    return out


def script(bank: Bank, i: int | None) -> str:
    return "(pause)" if i is None else bank.samples[i][3]


def banks_folder(romfs: str) -> str:
    return os.path.join(romfs, *AUDIO_DIR)


def relocate(audio_folder: str, slot: int, new_city: str, new_name: str, loc_id: int | None,
             name_id: int | None, write: bool = True) -> list[str]:
    """Plan (and with write=True apply) the swap in every bank. Returns a readable report, one line each."""
    report = []
    banks = []
    for name in present(audio_folder):
        bank = Bank(audio_folder, name)
        p = plan(bank, slot, new_city, new_name, loc_id, name_id)
        for v, rep, how in p:
            bank.point(v, rep)
            report.append(f"{name}\t{v}\t{how}\t{bank.samples[v][3]}\t->\t{script(bank, rep)}")
        banks.append(bank)
    if write:
        for bank in banks:
            bank.save()
    return report


def present(audio_folder: str) -> list[str]:
    """The banks this install has (both .KEY and .TBL)."""
    return [b for b in BANKS if all(os.path.exists(os.path.join(audio_folder, b + x)) for x in (".KEY", ".TBL"))]


def lookup_id(table: dict[int, str], text: str) -> int | None:
    """An id from CUSTOMTEAMLOCATIONS/CUSTOMTEAMNAMES by its name, ignoring case."""
    t = text.strip().lower()
    return next((k for k, v in table.items() if v.strip().lower() == t), None)
