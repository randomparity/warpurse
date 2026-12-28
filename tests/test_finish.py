"""Task 3's one test: a claim is finished once, and its task can't be claimed again. The spec is specs/epic-3/tasks.md.
WARPURSE_UNDER_TEST and WARPURSE_CASES work as in test_alive.py."""

import os
import pathlib
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import TASK, Clock, Records, stamp

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFGHI"
OLD, NEW, FIRST = "0123456789abcdef", "fedcba9876543210", "00112233445566aa"  # OLD is the claim that finishes
SHA, OTHER_SHA = "c" * 40, "c" * 39 + "d"


# The records of one claim. Every time is in minutes ago.
def claimed(token, at, task=TASK):
    return {task + "claimed-%s.json" % token: {"at": at, "agent": "earlier"}}


def finished(token, at):
    return {TASK + "finished-%s.json" % token: {"at": at, "commit": SHA}}


def ended(token, at, silent_since, by):
    return {TASK + "ended-%s.json" % token: {"at": at, "silent_since": silent_since, "by": by}}


CLAIM = ("claim", "--agent=a")
FINISH, FINISH_OTHER = (("finish", "--claim=" + OLD, "--commit=" + sha) for sha in (SHA, OTHER_SHA))
TAKEN_BEFORE = claimed(FIRST, 200) | ended(FIRST, 20, 200, OLD) | claimed(OLD, 20)
TAKEOVER = ended(OLD, 5, 120, NEW) | claimed(NEW, 5)
UNRELATED = {"toy/e1/t2/task.json": {}}
ROWS = (  # the case, what happens, the records beside task.json, the trap on the way, the command and the right answer
    ("A", "an unrelated record lands just before its push", TAKEN_BEFORE, ("land", UNRELATED), FINISH, "success"),
    ("B", "the same finish again", claimed(OLD, 20) | finished(OLD, 5), (), FINISH, "success, nothing added"),
    ("C", "a finish with another commit", claimed(OLD, 20) | finished(OLD, 5), (), FINISH_OTHER, "finished"),
    ("D", "the connection drops after the finish arrived", claimed(OLD, 20), ("drop after",), FINISH, "success"),
    ("D", "the connection drops before the finish arrived", claimed(OLD, 20), ("drop before",), FINISH, "success"),
    ("E", "it ended, and the next one finished", claimed(OLD, 120) | TAKEOVER | finished(NEW, 1), (), FINISH, "ended"),
    ("F", "a takeover lands just before its push", claimed(OLD, 120), ("land", TAKEOVER), FINISH, "ended"),
    ("G", "the claim has been silent for 2 hours and nobody took it", claimed(OLD, 120), (), FINISH, "success"),
    ("H", "another task's token", claimed(OLD, 20, "toy/e1/t10/") | claimed(NEW, 5), (), FINISH, "no such claim"),
    ("I", "a claim on a task finished just now", claimed(OLD, 20) | finished(OLD, 0), (), CLAIM, "finished"),
    ("I", "a claim on a task finished 2 days ago", claimed(OLD, 2890) | finished(OLD, 2880), (), CLAIM, "finished"))
SUCCESS = (0, '{"finished": "%s"}' % OLD)
RIGHT = {"success": SUCCESS, "success, nothing added": SUCCESS, "finished": (3, '{"refused": "finished"}'),
         "ended": (3, '{"refused": "ended"}'), "no such claim": (1, '{"error": "no such claim"}')}


class Finish(unittest.TestCase):
    def problem(self, row):
        """Return what's wrong with the answer or the records after a row's command, or nothing."""
        _, _, planted, trap, command, right = row
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, Clock(ahead=3 * 3600) as clock:
            records = Records(pathlib.Path(top), clock)
            since = records.plant({TASK + "task.json": {}} | planted)
            since = trap and records.trap(*trap) or since
            started = stamp(clock.now())
            code, out, err = records.run(*command)
            ended_at = stamp(clock.now())
            added, mine = records.added(since), TASK + "finished-%s.json" % OLD
            saw = "%s with exit code %s\nGit said:\n%s" % (out or "nothing", code, err[-600:])
            if (code, out) != RIGHT[right]:
                return "the right answer is %s with exit code %d, not %s" % (*RIGHT[right][::-1], saw)
            if added != ("A " + mine if right == "success" else ""):
                return "it changed these files:\n%s\nIt answered %s" % (added or "none", saw)
            if right == "success":
                record = records.read(mine)
                if record != {"at": record.get("at"), "commit": SHA} or not started <= str(record["at"]) <= ended_at:
                    return "the record needs commit %s and a time from %s to %s: %s" % (SHA, started, ended_at, record)
            if trap and not (records.hub / "sprung").exists():
                return "nothing went wrong on the way, so this tested nothing"

    def test_a_claim_is_finished_once_and_its_task_stays_closed(self):
        with tempfile.TemporaryDirectory() as top, Clock() as clock:
            code, _, err = Records(pathlib.Path(top), clock).run("finish", "--help")
            self.assertEqual(code, 0, "there's no finish command yet: " + err)
        rows = [row for row in ROWS if row[0] in CASES]
        with ThreadPoolExecutor(len(ROWS)) as pool:
            for row, problem in zip(rows, pool.map(self.problem, rows)):
                with self.subTest(case=row[0], what=row[1]):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
