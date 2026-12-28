"""Checks 1 to 3 as they run on GitHub, against a stand-in claim step: right, and wrong in one way at a time."""

import contextlib
import io
import multiprocessing
import pathlib
import re
import shutil
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from proof import checks
from tests.local_github import LocalGitHub

SIDE_BY_SIDE = 4
SILENT = 6  # seconds. Records hold whole seconds, so a shorter limit would trip over a busy machine
RIGHT, SWEEP, NOTHING = "", "ends every silent claim", "isn't there"

# The mode, the only race it needs, what the stand-in does, and a pattern for the reason that the check must give.
# Check 3 mostly waits, so it's mixed with the races, which keep the machine busy.
CASES = [
    ("check-2", None, RIGHT, None),
    ("check-3", None, RIGHT, None),
    ("check-3", None, SWEEP, None),
    ("check-2", "2-epic-usd", "counts only open claims", "epic-usd: 6 machines got a claim, not 5"),
    ("check-3", None, "one sign of life is enough", "the silent run's claim wasn't ended"),
    ("check-2", "2-epic-usd", "charges finished claims in full", "epic-usd: 4 machines got a claim, not 5"),
    ("check-3", None, "ignores signs of life", "the living run lost its claim"),
    ("check-2", "2-project-usd", "ignores the project's limit", "project-usd: 12 machines got a claim, not 5"),
    ("check-3", None, "accepts a late finish", "the dead run's finish should have been ended"),
    ("check-2", "2-project-usd", "counts one epic only", "project-usd: 11 machines got a claim, not 5"),
    ("check-3", None, "allows a third try", "a third claim should have been tries"),
    ("check-2", "2-project-minutes", "counts one epic only", "project-minutes: 12 machines got a claim, not 0"),
    ("check-1", None, RIGHT, None),
    ("check-1", None, "doesn't look again", "[2-8] machines got a claim, not 1"),
    ("check-1", None, "rewrites a record", "e1/t1/task.json was changed after it was added"),
    ("check-1", None, "claims for nothing", "set aside 0 dollars, not 10"),
    ("checks", None, NOTHING, "MISSING"),
]


def in_turn(add, turn=threading.Lock()):
    """The machines' own records, one at a time. Only the claims have to collide here, and this saves half the work."""
    def wait_and_add(machine, files):
        with turn:
            add(machine, files)
    return wait_and_add


def run(case):
    """All thirteen machines in one mode, in a process of its own. Returns their results and what they printed."""
    mode, race, wrong, _ = case
    races = {name: n for name, n in checks.RACES.items() if race in (None, name)}
    changes = {"RACES": races, "SILENT": {mode: SILENT}, "LEAD": 3, "POLL": 0.1 if mode == "check-3" else 0.5}
    printed = io.StringIO()
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(printed):
        root = pathlib.Path(folder) / "under-test"
        root.mkdir()
        if wrong == NOTHING:
            changes = {"RACES": dict.fromkeys(races, 3)}  # three machines show it as well as twelve
        else:
            (root / "warpurse").mkdir()
            shutil.copy(pathlib.Path(__file__).with_name("stand_in.py"), root / "warpurse" / "__main__.py")
            checks.Machine.add = in_turn(checks.Machine.add)
        patches = LocalGitHub(folder).patches(STAND_IN_WRONG=wrong) + [
            mock.patch.multiple(checks, ROOT=root, **changes)]
        for patch in patches:
            patch.start()
        with ThreadPoolExecutor(13) as pool:
            return list(pool.map(lambda n: checks.main(n, mode), range(13))), printed.getvalue()


class StandIn(unittest.TestCase):
    def test_the_right_one_passes_and_each_wrong_one_fails_for_its_own_reason(self):
        with multiprocessing.get_context("spawn").Pool(SIDE_BY_SIDE, maxtasksperchild=1) as pool:
            for case, (results, printed) in zip(CASES, pool.imap(run, CASES)):
                mode, _, wrong, reason = case
                with self.subTest(mode, stand_in=wrong or "right"):
                    self.assertEqual(results, [not reason] + [True] * 12)
                    result = printed.split("=== result ===\n")[-1]  # the rest is long, so failures don't show it
                    if wrong == NOTHING:
                        self.nothing_built(printed, result)
                    else:
                        self.assertIn("check %s: %s" % (mode[-1], "FAIL" if reason else "PASS"), result)
                        self.assertRegex(result, reason or "PASS")
                    self.assertNotRegex(result, "came .* seconds late|couldn't be finished")

    def nothing_built(self, text, result):
        """The whole program, with every check it runs, and what it prints for a judge."""
        self.assertEqual(re.findall(r"check (\d): (\w+)", result), [(str(n), "MISSING") for n in (1, 2, 3)])
        self.assertEqual(text.count("No module named warpurse"), 5 * 3 + 1)
        for shown in (r"A\tr5-1-c2-epic-usd/e1/epic\.json", r"version under test: \w{40}\n",
                      r'r5-1-c1/limits\.json \{"usd": 1000, "minutes": 1000, "silent_seconds": 3600\}',
                      r"every move of main.*\n\S+Z \w{40} -> \w{40}\n  no tests ran on it"):
            self.assertTrue(re.search(shown, text), "not printed: " + shown)


if __name__ == "__main__":
    unittest.main()
