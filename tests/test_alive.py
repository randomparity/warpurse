"""Task 2's one test: signs of life, on GitHub's clock. The spec is specs/epic-3/tasks.md. It takes about 90 seconds,
which is how long case H has to last.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try, and WARPURSE_CASES=AC runs only
those cases.
"""

import os
import pathlib
import re
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import TASK, TRAPS, Clock, Records, stamp

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFGH"
OLD, NEW = "0123456789abcdef", "fedcba9876543210"  # the claim that shows a sign, and another agent's
CLAIMED = {TASK + "claimed-%s.json" % OLD: {"at": 20, "agent": "old"}}  # 20 minutes ago
SILENT = {TASK + "claimed-%s.json" % OLD: {"at": 120, "agent": "old"}}
FINISHED = CLAIMED | {TASK + "finished-%s.json" % OLD: {"at": 5, "commit": "c" * 40}}
TAKEOVER = {TASK + "ended-%s.json" % OLD: {"at": 5, "silent_since": 120, "by": NEW},
            TASK + "claimed-%s.json" % NEW: {"at": 5, "agent": "new"}}
ELSEWHERE = {"toy/e1/t10/claimed-%s.json" % OLD: {"at": 20, "agent": "old"},
             TASK + "claimed-%s.json" % NEW: {"at": 5, "agent": "new"}}
ROWS = (  # the case, what happens, the records beside task.json, what goes wrong, the commands and the right answer
    ("A", "a claim, then two signs of life", {}, "", "claim alive alive", "success"),
    ("B", "the claim has ended", SILENT | TAKEOVER, "", "alive", "ended"),
    ("C", "the claim is finished", FINISHED, "", "alive", "finished"),
    ("D", "a takeover lands just before its push connects", SILENT, "land", "alive", "ended"),
    ("E", "the connection drops after the sign arrived", CLAIMED, "drop after", "alive", "success"),
    ("E", "the connection drops before the sign arrived", CLAIMED, "drop before", "alive", "success"),
    ("F", "the claim has been silent for 2 hours and nobody took it", SILENT, "", "alive", "success"),
    ("G", "the token belongs to a claim of another task", ELSEWHERE, "", "alive", "no such claim"),
    ("H", "the clock never answers a claim", {}, "silent clock", "claim", "gave up"),
    ("H", "the clock never answers a sign", CLAIMED, "silent clock", "alive", "gave up"))
RIGHT = {"ended": (3, '{"refused": "ended"}'), "finished": (3, '{"refused": "finished"}'),
         "no such claim": (1, '{"error": "no such claim"}'), "gave up": (1, '{"error": "gave up", "claim": "TOKEN"}')}


class Alive(unittest.TestCase):
    def problem(self, row):
        """Return what's wrong with the first bad answer of a row, or nothing."""
        _, _, planted, wrong, commands, right = row
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, \
                Clock(ahead=3 * 3600, silent=wrong == "silent clock") as clock:
            records, token = Records(pathlib.Path(top), clock), OLD
            since = records.plant({TASK + "task.json": {}} | planted)
            if wrong in TRAPS:
                since = records.trap(wrong, TAKEOVER if wrong == "land" else None) or since
            for command in commands.split():
                started, claiming = int(clock.now()), command == "claim"
                code, out, err = records.run(command, *(["--agent=a"] if claiming else ["--claim=" + token]))
                times = [stamp(second) for second in range(started, int(clock.now()) + 1)]
                if claiming and (made := re.search('"claim": "([a-z0-9]+)"', out)):
                    token = made[1]
                want = RIGHT.get(right) or (0, '{"%s": "TOKEN"}' % command)
                new = "A " + TASK + ("claimed-TOKEN.json" if claiming else "alive-TOKEN-[a-z0-9]+.json")
                added = records.added(since)
                saw = "%s with exit code %s\nGit said:\n%s" % (out or "nothing", code, err[-600:])
                if (code, out) != (want[0], want[1].replace("TOKEN", token)):
                    return "the right answer is %s with exit code %d, not %s" % (want[1], want[0], saw)
                if not re.fullmatch(new.replace("TOKEN", token) if right == "success" else "", added):
                    return "%s changed these files:\n%s\nIt answered %s" % (command, added or "none", saw)
                if right == "success":
                    record = records.read(added[2:])
                    if record.pop("at", None) not in times or record != ({"agent": "a"} if claiming else {}):
                        return "the record should have a time from %s to %s and holds %s" % (
                            times[0], times[-1], records.read(added[2:]))
                    since = records.git(records.hub, "rev-parse", "main")
            if clock.repeated:
                return "it asked the same address for the time twice"
            if wrong in TRAPS and not (records.hub / "sprung").exists():
                return "nothing went wrong on the way, so this tested nothing"

    def test_a_sign_of_life_adds_one_record_at_githubs_time(self):
        with tempfile.TemporaryDirectory() as top, Clock() as clock:
            code, _, err = Records(pathlib.Path(top), clock).run("alive", "--help")
            self.assertEqual(code, 0, "there's no alive command yet: " + err)
        rows = [row for row in ROWS if row[0] in CASES]
        with ThreadPoolExecutor(len(ROWS)) as pool:
            for row, problem in zip(rows, pool.map(self.problem, rows)):
                with self.subTest(case=row[0], what=row[1]):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
