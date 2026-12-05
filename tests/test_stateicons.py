from fmlib import stateicons as S

HAVE = set(S.SLOT_STATE)


def test_stock_league_changes_nothing():
    assert S.plan(list(S.SLOT_STATE), HAVE) == {}


def test_swap_across_states():
    st = list(S.SLOT_STATE)
    st[25], st[26] = "co", "az"                  # Arizona and Colorado swap places
    assert S.plan(st, HAVE) == {"az": "co", "co": "az"}


def test_shared_icon_keeps_its_state_missing_state_blank():
    st = list(S.SLOT_STATE)
    st[12] = "or"                                # Eugene in the Athletics' place: CA stays for the Dodgers...
    st[22] = "ky"                                # Louisville in Milwaukee's: no Kentucky icon
    assert S.plan(st, HAVE) == {"wi": None}


def load_tests(loader, tests, pattern):
    """Run the plain test functions under unittest too (CI uses unittest discover)."""
    import unittest
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            tests.addTest(unittest.FunctionTestCase(fn))
    return tests
