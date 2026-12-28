"""Task 4's one test: a claim that's silent for 60 minutes loses its task to exactly one other. The spec is
specs/epic-3/tasks.md. WARPURSE_UNDER_TEST and WARPURSE_CASES work as in test_alive.py."""

import json
import os
import pathlib
import re
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import TASK, Clock, Records, stamp
from tests.test_finish import FIRST, OLD, SHA, UNRELATED, claimed, ended, finished

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFGHIJ"
SECOND = 1 / 60  # every time is in minutes ago


def sign(token, at, word="5" * 16, task=TASK):
    return {task + "alive-%s-%s.json" % (token, word): {"at": at}}


SILENT = claimed(OLD, 120)
THREE_SIGNS = sign(OLD, 90, "1" * 16) | sign(OLD, 60 - 10 * SECOND, "5" * 16) | sign(OLD, 75, "9" * 16)
# No real clock gives these times: a claim made after that end can't be silent yet. They show whose signs count.
TAKEN_BEFORE = claimed(FIRST, 200) | sign(FIRST, 30) | ended(FIRST, 29, 30, OLD)
ELSEWHERE = {"toy/e1/t2/finished-%s.json" % OLD: {"at": 5, "commit": SHA}} | claimed(OLD, 20, "toy/e1/t2/")
for other in "toy/e1/t10/", "toy/e2/t1/":
    ELSEWHERE |= claimed(OLD, 120, other) | sign(OLD, 5, task=other)
ROWS = (  # the case, what happens, the records beside task.json, the trap on the way and the right answers
    ("A", "eight copies go for it, and each first push loses", SILENT, ("land on eight", UNRELATED),
     "claim" + " taken" * 7),
    ("B", "the latest of three signs is 59:50 old", SILENT | THREE_SIGNS, (), "taken"),
    ("C", "the last sign is 60:01 old", SILENT | sign(OLD, 60 + SECOND), (), "claim"),
    ("D", "it's 61 minutes old and never showed a sign", claimed(OLD, 61), (), "claim"),
    ("E", "a sign lands just before the push", SILENT, ("land", sign(OLD, 0)), "taken"),
    ("F", "a finish lands just before the push", SILENT, ("land", finished(OLD, 0)), "finished"),
    ("G", "the connection drops after the takeover arrived", SILENT, ("drop after",), "claim"),
    ("H", "an earlier claim ended, and has a fresh sign", SILENT | TAKEN_BEFORE, (), "claim"),
    ("I", "other tasks have fresh signs and a finish", SILENT | ELSEWHERE, (), "claim"),
    ("J", "a claim and a sign by the commands, 61 minutes ago", {}, (), "claim"))
REFUSED = {(3, '{"refused": "%s"}' % word): word for word in ("taken", "finished", "ended")}


def short(code, out):
    """Return an answer in one word if it's a right one for some case, or else in full."""
    if code == 0 and re.fullmatch('{"(claim|alive)": "[a-z0-9]{12,}"}', out):
        return out.split('"')[1]
    return REFUSED.get((code, out), "%s with exit code %s" % (out or "nothing", code))


class Takeover(unittest.TestCase):
    def problem(self, row):
        """Return what's wrong with the answers or the records after a row's commands, or nothing."""
        case, _, planted, trap, right = row
        ahead = -3 * 3600 if case == "B" else 3 * 3600  # so that the machine's own clock is wrong in both B and C
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, \
                Clock(ahead, still=case in "BC") as clock:
            records, old = Records(pathlib.Path(top), clock), OLD
            since = records.plant({TASK + "task.json": {}} | planted)
            if case == "J":
                old = json.loads(records.run("claim", "--agent=old")[1])["claim"]
                records.run("alive", "--claim=" + old)
                clock.ahead += 61 * 60
                since = records.git(records.hub, "rev-parse", "main")
            paths = records.git(records.hub, "ls-tree", "--name-only", "main", TASK).split()
            last = max(records.read(path)["at"] for path in paths if re.search("/(claimed|alive)-" + old, path))
            since = trap and records.trap(*trap) or since
            clones = [shutil.copytree(records.clone, records.clone.with_name("copy%d" % n))
                      for n in range(len(right.split()))]
            started = stamp(clock.now())
            with ThreadPoolExecutor(len(clones)) as pool:
                ran = list(pool.map(lambda clone: records.run("claim", "--agent=" + clone.name, clone=clone), clones))
            ended_at = stamp(clock.now())
            answers, commits = [short(code, out) for code, out, _ in ran], records.commits(since)
            saw = "%s\nNew commits: %s\nGit said to one:\n%s" % (", ".join(answers), commits, ran[0][2][-600:])
            pushed = not trap or (records.hub / "sprung").exists()
            if set(answers) == {"taken"} and ("claim" in right or not pushed):
                return "a silent claim is still taken. " + ran[0][2][-600:]
            if sorted(answers) != sorted(right.split()):
                return "the right answer is %s, not %s" % (right, saw)
            if not pushed:
                return "nothing went wrong on the way, so this tested nothing"
            if "claim" not in right:
                return commits and "a refusal should add nothing: " + saw
            winner = answers.index("claim")
            new = json.loads(ran[winner][1])["claim"]
            files = [TASK + "claimed-%s.json" % new, TASK + "ended-%s.json" % old]
            if commits != [["A " + file for file in files]]:
                return "one commit should add %s and nothing else: %s" % (" and ".join(files), saw)
            claim, end = map(records.read, files)
            if not all(started <= str(record.pop("at", "")) <= ended_at for record in (claim, end)) or (
                    claim, end) != ({"agent": clones[winner].name}, {"silent_since": last, "by": new}):
                return "the claim should name %s, and the end %s and %s, each with a time from %s to %s: %s" % (
                    clones[winner].name, last, new, started, ended_at, [records.read(file) for file in files])
            later = (("alive", "--claim=" + old), ("finish", "--claim=" + old, "--commit=" + SHA),
                     ("alive", "--claim=" + new))
            after = [short(*records.run(*words)[:2]) for words in later]
            if after != ["ended", "ended", "alive"] or len(records.commits(since)) != 2:
                return "then the old agent's alive and finish should be told ended, and the new one's alive should " \
                       "add a sign: %s, %s" % (after, records.commits(since))

    def test_a_silent_claim_loses_its_task_to_exactly_one_other(self):
        rows = [row for row in ROWS if row[0] in CASES]
        with ThreadPoolExecutor(len(ROWS)) as pool:
            for row, problem in zip(rows, pool.map(self.problem, rows)):
                with self.subTest(case=row[0], what=row[1]):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
