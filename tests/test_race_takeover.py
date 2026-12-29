"""Epic 4, task 2's one test: the race for a silent agent's task passes on one machine, and its verdict tells right
evidence from wrong. The spec, with the numbered rows, is specs/epic-4/tasks.md.

MODE=takeover in proof/run.py starts it. First the whole race runs, with the real commands, a local repo and a local
clock. Then machine 0 leads again for each piece of evidence, alone: as soon as it has posted the start time, the test
puts the other machines' commits and answers in the repo, spoiled in one way. The log's line for each machine's command
also says "ended at TIME (SECONDS)".
"""

import calendar
import contextlib
import copy
import io
import json
import pathlib
import re
import tempfile
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from proof import checks, probes, run
from tests.local_github import REPO, LocalGitHub
from tests.records import stamp

NOTES, TASK, OTHER = "proof/5-1/", "r5-1-c1/e1/t1/", "r5-1-c1/e1/t10/ended-0123456789ab.json"
X = "f" * 16  # a token that nobody was told
TAKEN = 3, {"refused": "taken"}
ODD = (3, {"refused": "finished"}), (3, {"refused": "ended"}), (1, {"error": "gave up", "claim": X}), (
    1, {"error": "no such task"})
# So that the machines collide: a push that adds a claim waits a second before it's let in.
SLOW = 'read old new ref\n[ -z "$(git diff --name-only $old $new -- "*/t1/claimed-*")" ] || sleep 1\n'


def seconds(record):
    return calendar.timegm(time.strptime(record["at"], "%Y-%m-%dT%H:%M:%SZ"))


def says(row, code, answer):
    row.update(code=code, out=json.dumps(answer) + "\n")


def calm(e):
    for row in e.rows:
        row["err"] = ""


def late(e, n):
    row = e.rows[n - 1]
    row.update({key: value + 1.5 for key, value in row.items() if isinstance(value, float)})


def split(e, *order):
    """Put the end and the new claim in two commits, in this order."""
    e.commits[:] = [{path: e.commits[0][path]} for path in order]


def date(e, path):
    e.commits[0][path]["at"] = stamp(seconds(e.sign) + 59 * 60)


def second(e, n):
    says(e.rows[n - 1], 0, {"claim": X})
    e.commits.append({TASK + "claimed-%s.json" % X: {**e.claim, "agent": "machine-%d" % n}})


def nobody(e):
    says(e.rows[e.winner - 1], *TAKEN)
    e.commits.clear()


def spoiled(winner):
    """Each wrong evidence: its row in the spec, the verdict, who won, what spoils it, and options for replay."""
    def fail(row, spoil, by=winner, **more):
        return row, "FAIL", by, spoil, more

    yield fail(1, lambda e: e.commits[0].pop(e.end_path))
    yield fail(2, lambda e: split(e, e.end_path, e.claim_path))
    yield fail(3, lambda e: split(e, e.claim_path, e.end_path))
    yield fail(4, lambda e: e.end.update(by=X))
    yield fail(5, lambda e: e.end.update(silent_since=e.old["at"]))
    yield fail(6, lambda e: date(e, e.end_path))
    yield fail(6, lambda e: date(e, e.claim_path))
    yield fail(7, lambda e: e.claim.pop("at"))
    yield fail(8, lambda e: e.commits[0].update({OTHER: {**e.end, "silent_since": e.end["at"]}}))
    yield fail(9, lambda e: second(e, 8), winner % 7 + 1)
    yield fail(10, nobody)
    # The old records go wrong in the winner's own commit, or in one after it.
    yield fail(11, lambda e: e.commits[0].update({e.old_path: None}))
    yield fail(11, lambda e: e.commits.append({e.old_path: None}))
    yield fail(12, lambda e: e.commits[0].update({e.sign_path: {**e.sign, "x": 1}}))
    yield fail(12, lambda e: e.commits.append({e.sign_path: {"at": e.end["at"]}}))
    yield fail(13, lambda e: e.commits[0].pop(e.end_path), free=True)
    yield fail(13, lambda e: None, free=True)
    for odd in ODD:
        for n in set(range(1, 9)) - {winner}:
            yield fail(14, lambda e, n=n, odd=odd: says(e.rows[n - 1], *odd))
    for odd in TAKEN, *ODD:
        yield fail(15, lambda e, odd=odd: says(e.rows[e.winner - 1], *odd))
    yield 16, "DOESN'T COUNT", winner, calm, {}
    for n in winner, winner % 8 + 1:
        yield 17, "DOESN'T COUNT", winner, lambda e, n=n: late(e, n), {}
    yield fail(18, lambda e: (e.commits[0].pop(e.end_path), calm(e)))


class Takeover(unittest.TestCase):
    def setUp(self):
        self.assertIn("takeover", checks.MODES, "the race program has no mode takeover yet")
        folder, stack = tempfile.TemporaryDirectory(ignore_cleanup_errors=True), contextlib.ExitStack()
        self.addCleanup(folder.cleanup)
        self.addCleanup(stack.close)
        local, self.printed = LocalGitHub(folder.name), io.StringIO()
        for patch in (*local.patches(MODE="takeover", MACHINE="0"), contextlib.redirect_stdout(self.printed),
                      # No machine waits long for another one that broke.
                      mock.patch.object(checks, "wait_for", lambda *args: probes.wait_for(args[0], 40, *args[2:]))):
            stack.enter_context(patch)
        self.hub, self.top = local.bare(REPO + "-claims"), pathlib.Path(folder.name)
        self.hook = self.hub / "hooks" / "pre-receive"
        self.hook.write_text("#!/bin/sh\n" + SLOW)
        self.seed = local.clone(self.top / "seed", REPO + "-claims", key="any")

    def notes(self, kind):
        """What the machines told each other, by name."""
        return {path.stem: json.loads(path.read_text()) for path in (self.seed.path / NOTES / kind).glob("*.json")}

    def update(self):
        self.seed.must("fetch", "-q", "origin")
        self.seed.must("reset", "-q", "--hard", "origin/main")

    def old(self):
        """The records of the race's task by path, without task.json."""
        folder = self.seed.path / TASK
        return {TASK + path.name: json.loads(path.read_text()) for path in sorted(folder.glob("*-*.json"))}

    def commit(self, records):
        """Add, change or remove some records in one commit."""
        for path, record in records.items():
            file = self.seed.path / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.unlink() if record is None else file.write_text(json.dumps(record) + "\n")
        self.seed.must("add", "-A")
        self.seed.must("commit", "-q", "--allow-empty", "-m", "test")

    def verdict(self, passed):
        """The first line of the last block, which has to agree with machine 0's result."""
        word = self.printed.getvalue().split("=== result ===\n")[-1].split("\n")[0]
        self.assertEqual(passed, word == "PASS")
        return word

    def whole_race(self):
        with ThreadPoolExecutor(13) as pool:
            first, *others = pool.map(lambda n: checks.main(n, "takeover") if n else run.main() == 0, range(13))
        log = self.printed.getvalue()
        self.assertEqual(others, [True] * 12, log[-6000:])
        self.assertEqual(self.verdict(first), "PASS", log[-6000:])
        self.assertEqual(len(re.findall(r"(?m)^\$ warpurse claim ", log)), 8)
        for n in range(1, 9):
            self.assertRegex(log.split("=== every machine's answer")[1],
                             r"\nmachine-%d: started the command at .*\bended at \S+Z \(\d+\.\d+\)" % n)
        self.update()
        start, records = self.notes("start")["race"]["at"], self.old()
        ages = sorted((path[len(TASK):].split("-")[0], round((start - seconds(record)) / 60))
                      for path, record in records.items())
        self.assertEqual([age for age in ages if age[1] > 1], [("alive", 61), ("claimed", 120)],
                         "the task's old records and their ages in minutes")
        self.rows, self.start = [self.notes("answer")["machine-%d" % n] for n in range(1, 9)], start
        self.winner = [row["code"] for row in self.rows].index(0) + 1

    def evidence(self, start, winner):
        """The same as the race's own, moved to a new start, with any machine as the winner."""
        moved = [{key: value + start - self.start if isinstance(value, float) else value for key, value in row.items()}
                 for row in copy.deepcopy(self.rows)]
        for key in "code", "out", "err":
            a, b = self.winner - 1, winner - 1
            moved[a][key], moved[b][key] = moved[b][key], moved[a][key]
        new = json.loads(moved[winner - 1]["out"].splitlines()[-1])["claim"]
        old = self.old() or {TASK + "claimed-%s.json" % ("0" * 12): {"at": stamp(start - 7200)},
                             TASK + "alive-%s-1.json" % ("0" * 12): {"at": stamp(start - 3660)}}
        (sign_path, sign), (old_path, claimed) = sorted(old.items())
        end_path, claim_path = old_path.replace("claimed", "ended"), TASK + "claimed-%s.json" % new
        end = {"at": stamp(start), "silent_since": sign["at"], "by": new}
        claim = {"at": stamp(start), "agent": "machine-%d" % winner}
        return types.SimpleNamespace(
            rows=moved, winner=winner, commits=[{end_path: end, claim_path: claim}], end=end, claim=claim,
            end_path=end_path, claim_path=claim_path, old=claimed, old_path=old_path, sign=sign, sign_path=sign_path)

    def replay(self, winner, spoil=lambda e: None, free=False):
        """Let machine 0 lead a race with this evidence, and return its verdict."""
        self.seed.must("push", "-q", "-f", "origin", self.base + ":refs/heads/main")
        post, add = checks.Machine.post, checks.Machine.add

        def posts(m, name, fields):
            post(m, name, fields)
            if name == "start/race":
                self.update()
                e = self.evidence(fields["at"], winner)
                spoil(e)
                for records in e.commits:
                    self.commit(records)
                self.commit({NOTES + "answer/%s.json" % row["agent"]: row for row in e.rows})
                self.seed.must("push", "-q", "origin", "HEAD:refs/heads/main")

        def adds(m, files):
            hidden = (TASK + "claimed-", TASK + "alive-") if free else ()
            add(m, {path: record for path, record in files.items() if not path.startswith(hidden)})

        with mock.patch.object(checks.Machine, "post", posts), mock.patch.object(checks.Machine, "add", adds):
            return self.verdict(run.main() == 0)

    def test_a_right_race_passes_and_wrong_evidence_doesnt(self):
        self.whole_race()
        self.hook.unlink()
        self.seed.must("reset", "-q", "--hard", self.seed.must("rev-list", "--max-parents=0", "HEAD"))
        self.commit({NOTES + "ready/machine-%d.json" % n: {} for n in range(1, 9)})
        self.base = self.seed.must("rev-parse", "HEAD")
        for winner in range(1, 9):
            with self.subTest("the same evidence", winner=winner):
                self.assertEqual(self.replay(winner), "PASS")
        for number, (row, verdict, winner, spoil, more) in enumerate(spoiled(self.winner)):
            with self.subTest(row=row, number=number):
                self.assertEqual(self.replay(winner, spoil, **more), verdict)


if __name__ == "__main__":
    unittest.main()
