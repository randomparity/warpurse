"""Epic 8's test of task 1: claims stay within an epic's budget, one launcher starts for each claim, and each cost is
written down once. The spec is in specs/epic-8/tasks.md. WARPURSE_UNDER_TEST and WARPURSE_CASES work as in
test_alive.py."""

import json
import os
import pathlib
import re
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import Clock, Records, stamp
from tests.test_finish import FIRST, NEW, OLD, SHA

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFG"
WHAT = {"A": "twelve claims at once, and money for five",
        "B": "a claim that just fits and loses its reply, and one that's a cent too much",
        "C": "a silent task is taken over, beside other epics and without the money",
        "D": "amounts that can't be read",
        "E": "alive with and without an amount",
        "F": "two starts at once, a lost reply, and claims that can't start",
        "G": "each cost is written once"}
# Commands that push run this in place of git-receive-pack. The first pushes wait for each other, so all have looked.
HOLD = """#!/bin/sh
cd "$1" || exit
echo >> pushes
tries=0
until [ "$(wc -l < pushes)" -ge %d ]; do
  [ $((tries += 1)) -lt 150 ] || { touch late; break; }
  sleep 0.1
done
exec git-receive-pack .
"""
MANY = "a random word"  # stands for any word that a command makes up
BUDGET = {"refused": "budget"}
CLAIM, STARTED, SPENT = {"claim": "TOKEN"}, {"started": "TOKEN"}, {"spent": "TOKEN"}


def cents(path, value):
    return {path + ".json": {"cents": value}}


# Records of one claim. Every time is in minutes ago.
def claimed(path, token, at, value):
    return {"%s/claimed-%s.json" % (path, token): {"at": at, "agent": "earlier", "cents": value}}


def ended(path, token, by):
    return {"%s/ended-%s.json" % (path, token): {"at": 5, "silent_since": 120, "by": by}}


def finished(path, token):
    return {"%s/finished-%s.json" % (path, token): {"at": 5, "commit": SHA}}


def spent(path, token, value):
    return {"%s/spent-%s.json" % (path, token): {"at": 5, "cents": value}}


class Budgets(Records):
    def plant(self, records, ref="refs/heads/main"):
        """Like the one in records.py, but only a record's times are minutes ago, so cents stay as they are."""
        for path, record in records.items():
            times = {key: stamp(self.clock.now() - 60 * record[key]) for key in ("at", "silent_since") if key in record}
            (self.seed / path).parent.mkdir(parents=True, exist_ok=True)
            (self.seed / path).write_text(json.dumps(record | times) + "\n")
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-q", "-m", "planted")
        self.git(self.seed, "push", "-q", "origin", "HEAD:" + ref)

    def now(self):
        """Return where main is, and the time."""
        return self.git(self.hub, "rev-parse", "main"), stamp(self.clock.now())

    def on(self, words, clone=None):
        """Run a command that's written as "command project/epic/task options"."""
        command, path, *options = words.split()
        parts = ["--%s=%s" % part for part in zip(("project", "epic", "task"), path.split("/"))]
        return self.run(command, *parts, *options, clone=clone)

    def together(self, lines):
        """Run commands at once, each in a clone of its own, and let none push until all have looked."""
        (self.hub / "hold").write_text(HOLD % len(lines))
        (self.hub / "hold").chmod(0o755)
        clones = [shutil.copytree(self.clone, self.clone.with_name("copy%d" % n)) for n in range(len(lines))]
        for clone in clones:
            self.git(clone, "config", "remote.origin.receivepack", "'%s'" % (self.hub / "hold"))
        with ThreadPoolExecutor(len(lines)) as pool:
            return list(pool.map(self.on, lines, clones))


class Money(unittest.TestCase):
    def check(self, repo, words, right, adds=None, lost=False):
        """Run a command and check its answer, its exit code and the records it adds, in one commit and at the clock's
        time. Return the claim's token."""
        since, started = repo.now()
        if lost:
            repo.trap("drop after")
        code, out, err = repo.on(words)
        saw = "%s\nanswered %s with exit code %s and added %s. It said:\n%s" % (
            words, out or "nothing", code, repo.commits(since), err[-600:])
        found = re.search('(--claim=|"claim": ")([a-z0-9]{12,})', words + out)
        token = found[2] if found else "none"
        sign = re.search("/alive-[a-z0-9]+-([a-z0-9]{12,}).json", repo.added(since))
        want = json.dumps(right).replace("TOKEN", token)
        self.assertEqual((out, code), (want, 3 if "refused" in right else 1 if "error" in right else 0), saw)
        records = {"%s/%s" % (words.split()[1], file.replace("TOKEN", token).replace("SIGN", sign[1] if sign else "")):
                   record for file, record in (adds or {}).items()}
        self.records(repo, since, [records] if records else [], started, saw, token)
        if lost:
            self.assertTrue((repo.hub / "sprung").exists(), "no reply was lost, so this tested nothing")
        return token

    def records(self, repo, since, right, started, saw, token=""):
        """Check that these commits were made after one, in any order, each with exactly these new records."""
        want = sorted(["A " + path for path in sorted(new)] for new in right)
        self.assertEqual(sorted(repo.commits(since)), want, saw)
        for path, record in (item for new in right for item in new.items()):
            got = repo.read(path)
            self.assertTrue(started <= str(got.pop("at", "")) <= stamp(repo.clock.now()), path + " has a wrong time")
            if record.get("by") == MANY and re.fullmatch("[a-z0-9]{12,}", str(got.get("by"))):
                got["by"] = MANY
            # As text, because 1 would equal true.
            self.assertEqual(json.dumps(got, sort_keys=True),
                             json.dumps(record, sort_keys=True).replace("TOKEN", token), "%s\n%s" % (path, saw))

    def race(self, repo, lines):
        """Return the answers of commands that ran at once, after checking that they did collide."""
        ran = repo.together(lines)
        self.assertFalse((repo.hub / "late").exists(), "they didn't all push at first: %s" % ran)
        return [(out, code) for code, out, _ in ran]

    def case_a(self, repo):
        tasks = ["toy/e1/t%d" % n for n in range(1, 13)]
        planted = cents("toy/e1/epic", 500)
        for task in tasks:
            planted |= cents(task + "/task", 100)
        repo.plant(planted)
        since, started = repo.now()
        answers = self.race(repo, ["claim %s --agent=a" % task for task in tasks])
        refused = answers.count((json.dumps(BUDGET), 3))
        got = {task: re.fullmatch('{"claim": "([a-z0-9]{12,})"}', out) for task, (out, code) in zip(tasks, answers)
               if code == 0}
        self.assertTrue(all(got.values()), answers)
        self.assertEqual((len(got), refused), (5, 7), "five claims and seven refusals are right: %s" % answers)
        right = [{"%s/claimed-%s.json" % (task, made[1]): {"agent": "a", "cents": 100}} for task, made in got.items()]
        self.records(repo, since, right, started, answers)

    def case_b(self, repo):
        # What's used is 43 + 79 + 0 + 210 + 420 + 840 = 1592. Counting any claim in another way gives another sum.
        less, more, nothing = "1" * 16, "2" * 16, "3" * 16
        repo.plant(cents("toy/e1/epic", 1592 + 105)
                   | claimed("toy/e1/t1", less, 20, 50) | finished("toy/e1/t1", less) | spent("toy/e1/t1", less, 43)
                   | claimed("toy/e1/t2", more, 20, 60) | spent("toy/e1/t2", more, 79)
                   | claimed("toy/e1/t3", nothing, 20, 11) | spent("toy/e1/t3", nothing, 0)
                   | claimed("toy/e1/t4", NEW, 20, 210) | finished("toy/e1/t4", NEW) | cents("toy/e1/t4/task", 210)
                   | claimed("toy/e1/t5", FIRST, 180, 420) | ended("toy/e1/t5", FIRST, OLD)
                   | claimed("toy/e1/t5", OLD, 5, 840)
                   | cents("toy/e1/t6/task", 105) | cents("toy/e1/t7/task", 1))
        self.check(repo, "claim toy/e1/t6 --agent=a", CLAIM, {"claimed-TOKEN.json": {"agent": "a", "cents": 105}}, True)
        self.check(repo, "claim toy/e1/t7 --agent=a", BUDGET)
        self.check(repo, "claim toy/e1/t4 --agent=a", {"refused": "finished"})

    def case_c(self, repo):
        # The silent claim was made when the task's amount was 130. A started record is no sign of life.
        planted = cents("toy/e1/t2/task", 1)
        for epic, budget in ("toy/e1", 230), ("toy/e2", 229):
            planted |= cents(epic + "/epic", budget) | cents(epic + "/t1/task", 100) | claimed(
                epic + "/t1", OLD, 120, 130) | {"%s/t1/started-%s.json" % (epic, OLD): {"at": 5, "by": "b" * 16}}
        for epic in "toy/e10", "toy-2/e1":
            planted |= cents(epic + "/epic", 40) | cents(epic + "/t1/task", 40) | claimed(epic + "/t1", NEW, 5, 40)
        repo.plant(planted)
        silent_since = repo.read("toy/e1/t1/claimed-%s.json" % OLD)["at"]
        self.check(repo, "claim toy/e1/t1 --agent=a", CLAIM, {
            "claimed-TOKEN.json": {"agent": "a", "cents": 100},
            "ended-%s.json" % OLD: {"silent_since": silent_since, "by": "TOKEN"}})
        self.check(repo, "claim toy/e1/t2 --agent=a", BUDGET)
        self.check(repo, "claim toy/e2/t1 --agent=a", BUDGET)

    def case_d(self, repo):
        planted, epics = {}, []
        bad = {"missing": None, "negative": -100, "fraction": 100.5, "text": "100", "true": True}
        for place in "epic", "task", "claim", "cost":
            for word, value in bad.items():
                epic, amounts = "toy/%s-%s" % (place, word), {"epic": 1000, "task": 100, "claim": 100, place: value}
                new = (cents(epic + "/epic", amounts["epic"]) | cents(epic + "/t1/task", amounts["task"])
                       | cents(epic + "/t2/task", 100) | claimed(epic + "/t2", OLD, 5, amounts["claim"]))
                if place == "cost":
                    new |= spent(epic + "/t2", OLD, value)
                planted |= {path: {key: held for key, held in record.items() if held is not None}
                            for path, record in new.items()}
                epics.append(epic)
        repo.plant(planted)
        for epic in epics:
            self.check(repo, "claim %s/t1 --agent=a" % epic, {"error": "unreadable budget"})
        self.check(repo, "claim toy/epic-true/t2 --agent=a", {"refused": "taken"})

    def case_e(self, repo):
        repo.plant(cents("toy/e1/t1/task", 100) | cents("toy/e2/epic", 500)
                   | cents("toy/e2/t1/task", 100) | claimed("toy/e2/t1", OLD, 5, 70)
                   | cents("toy/e2/t2/task", 100) | claimed("toy/e2/t2", NEW, 5, 0))
        sign = {"alive-TOKEN-SIGN.json": {}}
        token = self.check(repo, "claim toy/e1/t1 --agent=a", CLAIM, {"claimed-TOKEN.json": {"agent": "a"}})
        self.check(repo, "alive toy/e1/t1 --claim=" + token, {"alive": "TOKEN"}, sign)
        self.check(repo, "alive toy/e2/t2 --claim=" + NEW, {"alive": "TOKEN", "cents": 0}, sign)
        self.check(repo, "alive toy/e2/t1 --claim=" + OLD, {"alive": "TOKEN", "cents": 70}, sign, True)

    def case_f(self, repo):
        record = {"started-TOKEN.json": {"by": MANY}}
        repo.plant(claimed("toy/e1/t1", OLD, 5, 100) | claimed("toy/e1/t2", NEW, 5, 100)
                   | claimed("toy/e1/t3", FIRST, 180, 100) | ended("toy/e1/t3", FIRST, NEW)
                   | claimed("toy/e1/t4", FIRST, 20, 100) | finished("toy/e1/t4", FIRST))
        (since, started), start = repo.now(), "start toy/e1/t1 --claim=" + OLD
        answers = self.race(repo, [start, start])
        self.assertEqual(sorted(answers), [('{"refused": "started"}', 3), ('{"started": "%s"}' % OLD, 0)])
        self.records(repo, since, [{"toy/e1/t1/started-%s.json" % OLD: {"by": MANY}}], started, answers)
        self.check(repo, start, {"refused": "started"})
        self.check(repo, "start toy/e1/t2 --claim=" + NEW, STARTED, record, True)
        self.check(repo, "start toy/e1/t3 --claim=" + FIRST, {"refused": "ended"})
        self.check(repo, "start toy/e1/t4 --claim=" + FIRST, {"refused": "finished"})
        self.check(repo, "start toy/e1/t1 --claim=" + NEW, {"error": "no such claim"})

    def case_g(self, repo):
        repo.plant(cents("toy/e1/t1/task", 100) | claimed("toy/e1/t1", OLD, 120, 100)
                   | claimed("toy/e1/t2", FIRST, 180, 100) | ended("toy/e1/t2", FIRST, NEW)
                   | claimed("toy/e1/t3", NEW, 20, 100) | finished("toy/e1/t3", NEW))
        for task, token, cost in ("t1", OLD, 250), ("t2", FIRST, 0), ("t3", NEW, 40):
            words = "spent toy/e1/%s --claim=%s --cents=" % (task, token)
            self.check(repo, words + str(cost), SPENT, {"spent-TOKEN.json": {"cents": cost}}, task == "t1")
            self.check(repo, words + str(cost), SPENT)
            self.check(repo, words + str(cost + 1), {"refused": "spent"})
        self.check(repo, "spent toy/e1/t1 --claim=%s --cents=5" % NEW, {"error": "no such claim"})
        for wrong in "-1", "1.5", "many":
            code, out, err = repo.on("spent toy/e1/t2 --claim=%s --cents=%s" % (FIRST, wrong))
            self.assertEqual((out, code), ("", 2), "%s cents is a usage error: %s" % (wrong, err))

    def run_case(self, case):
        """Return what went wrong in a case, or nothing."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, Clock(ahead=3 * 3600) as clock:
            try:
                getattr(self, "case_" + case.lower())(Budgets(pathlib.Path(top), clock))
            except AssertionError as problem:
                return str(problem)

    def test_an_epic_stays_within_its_budget(self):
        with ThreadPoolExecutor(len(CASES)) as pool:
            for case, problem in zip(CASES, pool.map(self.run_case, CASES)):
                with self.subTest(case=case, what=WHAT[case]):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
