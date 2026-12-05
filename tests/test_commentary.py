import os
import struct
import tempfile

from fmlib.commentary import Bank, plan, relocate

LINES = [  # (folder, file, script)
    (r"BS\Stitch - Team\Team Nicknames", "PBP_TeamNickname_24_1.wav", "The Cardinals"),
    (r"BS\Stitch - Team\DD Team Nicknames", "PBP_DDStandAloneNickname_2211.wav", "the Stars"),
    (r"BS\Play By Play\Runner Scores\First Run Scores", "PBP_RScores_FirstRun_TS_24.wav",
     "And the Cardinals score first. It's 1-zip."),
    (r"BS\Play By Play\Runner Scores\First Run Scores", "PBP_RScores_FirstRun_Gen_02.wav",
     "And they'll score first, it's 1-zip."),
    (r"BS\End Inning Short\Runners Left", "PBP_InOrder_24a.wav", "1-2-3 go the Cardinals."),
    (r"BS\Play By Play\Inning Return\Stadium Specific", "PBP_InnStart_Stadium_24_02.wav", "Back here in St. Louis."),
    (r"Batter Up\Up Next", "PA_TeamUpNext_24.wav", "Up next for the Cardinals..."),
    (r"Batter Up\Up Next", "PA_TeamUpNext_119.wav", "Up next for the Stars..."),
    (r"BS\Stitch - Team\Team Nicknames", "PBP_TeamNickname_131.wav", "The Cardinal"),
]


def make_bank(folder, name):
    key = "".join(f'<SAMPLEFILE value="{i}" script="{s}">{d}\\{f}</SAMPLEFILE>\n'
                  for i, (d, f, s) in enumerate(LINES))
    with open(os.path.join(folder, name + ".KEY"), "w", encoding="cp1252") as fh:
        fh.write("<SAMPLES>\n" + key + "</SAMPLES>\n")
    head = bytearray(0x64)
    head[:4] = b"STBL"
    struct.pack_into("<I", head, 8, len(LINES))
    recs = b"".join(struct.pack("<IH", 100 + i, 0x0200) for i in range(len(LINES)))
    with open(os.path.join(folder, name + ".TBL"), "wb") as fh:
        fh.write(head + recs + bytes(16 * len(LINES)))


def test_plan_and_apply():
    with tempfile.TemporaryDirectory() as d:
        for n in ("PXP", "PA"):
            make_bank(d, n)
        got = {v: (rep, how) for v, rep, how in plan(Bank(d, "PXP"), 24, "Nashville", "Stars", 1116, 2211)}
        assert got[0][0] == 1                      # The Cardinals -> the Stars
        assert got[2][0] == 3                      # team line -> generic line
        assert got[4] == (None, "pause")           # nothing generic -> pause
        assert 5 not in got and 8 not in got      # park line and Stanford's "Cardinal" left alone
        assert got[6][0] == 7                      # PA: the same line for the Stars
        relocate(d, 24, "Nashville", "Stars", 1116, 2211)
        b = Bank(d, "PXP")
        assert b.record(0) == b.record(1)
        assert struct.unpack("<IH", b.record(4)) == (250, 0x0100)
        assert b.record(5) == struct.pack("<IH", 105, 0x0200)


def load_tests(loader, tests, pattern):
    """Run the plain test functions under unittest too (CI uses unittest discover)."""
    import unittest
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            tests.addTest(unittest.FunctionTestCase(fn))
    return tests
