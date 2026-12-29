"""Task 5's one test: the race for claims that end passes on one machine, and its counting tells right evidence from
wrong. The spec is specs/epic-3/tasks.md. MODE=ending in proof/run.py starts ending.main(number), one machine's part.
When GITHUB_ACTIONS is "true", it first takes WARPURSE_CLOCK out of the environment, and says so. ending.github_time()
is GitHub's time in seconds. count_ending.count(evidence) returns the reasons that the race fails, and the reasons that
it doesn't count. The evidence is the JSON that the log prints after "=== evidence ===":

project, start    the toy project, with its tasks in the epic e1, and the shared start by the machines' own clocks
machines, later   the rows of machines 1 to 12 and of the four commands that follow, like those of checks.command
before, after     every file of the toy project, by path
kept, commits     whether main still holds all it held before, and {"commit", "changes": [[letter, path], ...]} for each
                  commit since, in order
"""

import calendar
import collections
import contextlib
import copy
import functools
import importlib.util
import io
import json
import pathlib
import re
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from proof import checks, run
from tests.local_github import LocalGitHub
from tests.records import Clock, stamp

AHEAD = 3 * 3600  # seconds from the machine's clock to the test's, so a time from the wrong one shows
# A wrong command: machine-1 gets every task, and nothing is recorded. It shows what it could have used.
FAKE = """import json, os, sys
print([os.environ.get(name) for name in ("WARPURSE_CLOCK", "CLAIMS_KEY", "GITHUB_TOKEN")], file=sys.stderr)
won = "machine-1" in sys.argv
print(json.dumps({"claim": "f" * 16} if won else {"refused": "taken"}))
sys.exit(0 if won else 3)
"""
COMMANDS = {"claim silent": 7, "alive silent": 1, "finish silent": 2, "finish late": 1, "claim late": 1,
            "alive waking": 1, "claim waking": 1, "claim quiet": 1, "claim done": 1}
# The old agent's machine, its success, its new record's name and fields, and what the next machine is told then.
PAIRS = {"late": (7, "finished", "finished-%s", {"commit": "c" * 40}, "finished"),
         "waking": (9, "alive", "alive-%s-" + "5" * 16, {}, "taken")}


def seconds(at):
    return calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ"))


class Evidence:
    """A copy of a race's evidence in which the old agents keep `late` and `waking`, or lose them. Records go by task
    and name, such as "silent/task". Every change returns the copy."""

    def __init__(self, found, keep):
        self.e = copy.deepcopy(found)
        self.rows, self.top = self.e["machines"] + self.e["later"], self.e["project"] + "/e1/"
        self.old = {task: re.search(self.top + task + "/claimed-(.*).json", "\n".join(self.e["before"]))[1]
                    for task in ("silent", "quiet", "done", *PAIRS)}
        self.end = "silent/ended-" + self.old["silent"]
        self.at = self.record(self.end)["at"]
        self.sign = next(path for path in self.e["before"] if "/silent/alive-" in path)[len(self.top):-5]
        self.winner = [row["code"] for row in self.rows].index(0) + 1
        self.new = json.loads(self.rows[self.winner - 1]["out"])["claim"]
        for task, (n, word, name, more, refusal) in PAIRS.items():
            for old in self.added(task):
                self.drop(old)
            if keep:
                self.says(n, 0, {word: self.old[task]}).says(n + 1, 3, {"refused": refusal})
                self.put({task + "/" + name % self.old[task]: {"at": self.at, **more}})
            else:
                self.says(n, 3, {"refused": "ended"}).take(task)

    def added(self, task):
        """The names of a task's new records."""
        return [path[len(self.top):-5] for path in self.e["after"]
                if path.startswith(self.top + task) and path not in self.e["before"]]

    def record(self, name):
        return json.loads(self.e["after"][self.top + name + ".json"])

    def place(self, name):
        """The number of the commit that added a record."""
        return [["A", self.top + name + ".json"] in commit["changes"] for commit in self.e["commits"]].index(True)

    def says(self, n, code, answer, problem=""):
        self.rows[n - 1].update(code=code, out=json.dumps(answer) + "\n" if answer else "", problem=problem)
        return self

    def calm(self):
        """No push was turned away as out of date."""
        for row in self.rows:
            row["err"] = "! [remote rejected] main -> main (pre-receive hook declined)"
        return self

    def write(self, name, record, *sides):
        for side in sides or ("after",):
            self.e[side][self.top + name + ".json"] = json.dumps(record) + "\n"
        return self

    def log(self, letter, *names, place=None):
        """Put one commit in the history alone, at a place or at the end."""
        self.e["commits"].insert(len(self.e["commits"]) if place is None else place, {
            "commit": "d" * 40, "changes": [[letter, self.top + name + ".json"] for name in names]})
        return self

    def put(self, records, place=None):
        for name, record in records.items():
            self.write(name, record)
        return self.log("A", *records, place=place)

    def drop(self, name):
        """Take out a record as if nobody had added it."""
        self.e["after"].pop(self.top + name + ".json")
        for commit in self.e["commits"]:
            commit["changes"] = [change for change in commit["changes"] if change[1] != self.top + name + ".json"]
        return self

    def take(self, task):
        """Let the other agent take over `late` or `waking`."""
        n, new, since = PAIRS[task][0] + 1, task * 3, self.record(self.sign)["at"]
        return self.says(n, 0, {"claim": new}).put({
            "%s/ended-%s" % (task, self.old[task]): {"at": self.at, "silent_since": since, "by": new},
            "%s/claimed-%s" % (task, new): {"at": self.at, "agent": "machine-%d" % n}})


def failures(kept, lost):
    """Every evidence that has to fail: its row in the spec, the evidence, and what one of the reasons has to name."""
    good, x = kept(), "e" * 16
    old, new, agents = good.old, "silent/claimed-" + good.new, [row["agent"] for row in good.rows]
    now, fresh = {"at": good.at}, {"at": stamp(seconds(good.at) - 3599)}
    rival, over = good.winner % 6 + 1, good.place(good.end)
    loser = {"at": good.at, "agent": agents[rival - 1]}
    back, done, note = "silent/alive-%s-x" % old["silent"], "done/ended-" + old["done"], "quiet/claimed-" + x

    for task in PAIRS:
        yield 1, lost().drop("%s/ended-%s" % (task, old[task])), task, "open claims"
    for task in "quiet", "done":
        yield 1, kept().put({task + "/claimed-" + x: now, task + "/claimed-" + "f" * 16: now}), task, "open claims"
    second = kept().put({"silent/claimed-" + x: loser}, over + 1)
    yield 1, second.put({"silent/ended-" + x: now}), "silent", "open claims"
    yield 2, kept().put({back: now}, over + 1), back, "after it ended"
    yield 2, kept().put({"silent/alive-%s-x" % good.new: now}), good.new, "after it finished"
    yield 2, kept().put({done: now}), done, "after it finished"
    yield 3, kept().write(good.sign, fresh, "before", "after"), "silent", "60 minutes"
    yield 3, kept().put({note: now, "quiet/ended-" + old["quiet"]: now}), "quiet", "60 minutes"
    for n, name in ((good.winner, new), (15, "silent/finished-" + good.new), *(
            (PAIRS[task][0], good.added(task)[0]) for task in PAIRS)):
        yield 4, kept().drop(name), agents[n - 1], "isn't there"
    yield 4, kept().write(new, loser), agents[good.winner - 1], "holds"
    yield 4, kept().put({note: {"at": good.at, "agent": "machine-11"}}), note, "was added"
    yield 4, kept().put({good.added("waking")[0] + "x": now}), "waking/alive-", "was added"
    for race, task in (kept, "silent"), (lost, "late"), (lost, "waking"):
        place = race().place("%s/ended-%s" % (task, old[task]))
        yield 3, race().put({"%s/alive-%s-x" % (task, old[task]): fresh}, place), task, "60 minutes"
        for order in 1, -1:
            split = race()
            split.e["commits"][place:place + 1] = [
                {"commit": "d" * 40, "changes": [change]} for change in split.e["commits"][place]["changes"][::order]]
            yield 5, split, task, "one commit"
    # The files show what a rewritten history hides, and the history shows what was undone later.
    yield 6, kept().write(good.sign, {**good.record(good.sign), "x": 1}), good.sign, "was changed"
    gone, rewritten = kept(), kept()
    gone.e["after"].pop(gone.top + "done/task.json")
    yield 6, gone, "done/task", "was removed"
    for name in good.sign, new:
        yield 6, kept().log("M", name), name, "was changed"
        yield 6, kept().log("D", name).log("A", name), name, "was removed"
    rewritten.e["kept"] = False
    yield 6, rewritten, "rewritten"
    yield 6, kept().put({"quiet/note": now}), "quiet/note", "was added"
    yield 6, kept().log("A", "other/task").log("D", "other/task"), "other/task", "was added"
    for n, row in enumerate(good.rows, 1):
        said = json.loads(row["out"])
        yield 7, kept().says(n, 1, {"error": "gave up"}), row["agent"], "gave up"
        yield 7, kept().says(n, 4, said), row["agent"], "exit code 4"
        yield 7, kept().says(n, 0, {}), row["agent"], "exit code 0"
        yield 7, kept().says(n, row["code"], said, "it was still running"), row["agent"], "still running"
        yield 7, kept().says(n, None, {}, "it never reported"), row["agent"], "never reported"  # but it did start
        for word in "taken", "finished", "ended", "no":
            if n != good.winner and said != {"refused": word}:
                yield 7, kept().says(n, 3, {"refused": word}), row["agent"], word
    # A success where only a refusal is allowed fails, however good its records are.
    for n, task in (11, "quiet"), (12, "done"), (16, "silent"):
        end = {"quiet/ended-" + old["quiet"]: now} if n == 11 else {}
        again = kept().put({task + "/claimed-" + x: {**now, "agent": agents[n - 1]}, **end})
        yield 7, again.says(n, 0, {"claim": x}), agents[n - 1], "claim"
    for n, word, name, more in ((13, "alive", back, {}),
                                (14, "finished", "silent/finished-" + old["silent"], {"commit": "c" * 40})):
        yield 7, kept().says(n, 0, {word: old["silent"]}).put({name: now | more}), agents[n - 1], word
    second = kept().put({"silent/claimed-" + x: loser})  # after the winner finished, so it's never open beside it
    yield 7, second.says(rival, 0, {"claim": x}), "silent", "machines"
    gone = kept()
    gone.rows[15].update(checks.absent(agents[15], "it never ran"))
    yield 7, gone, agents[15], "never ran"
    for task, (n, *_, refusal) in PAIRS.items():
        nobody = lost().drop("%s/ended-%s" % (task, old[task])).drop("%s/claimed-%s" % (task, task * 3))
        for pair in nobody.says(n + 1, 3, {"refused": refusal}), kept().take(task):
            yield 7, pair, "machine-%d" % n, "machine-%d" % (n + 1)
    for race in kept, lost:
        for name in race().added(""):
            for bad in {}, {"at": "now"}, {"at": "2026-12-28T25:00:00Z"}:
                record = {key: value for key, value in race().record(name).items() if key != "at"}
                yield 8, race().write(name, record | bad), name, "time"


class Ending(unittest.TestCase):
    def race(self, *more, **env):
        """Run all thirteen machines. Return machine 0's exit code, the evidence and the whole log."""
        printed, env = io.StringIO(), {"MODE": "ending", "MACHINE": "0", **env}
        with tempfile.TemporaryDirectory() as folder, Clock(AHEAD) as clock, contextlib.ExitStack() as stack:
            for patch in (*LocalGitHub(folder).patches(WARPURSE_CLOCK=clock.address, **env), *more,
                          contextlib.redirect_stdout(printed)):
                stack.enter_context(patch)
            with ThreadPoolExecutor(13) as pool:
                first, *others = pool.map(lambda n: self.ending.main(n) if n else run.main(), range(13))
        log = printed.getvalue()
        self.assertEqual(others, [True] * 12, log[-4000:])
        self.assertIn("=== evidence ===\n", log)
        return first, json.JSONDecoder().raw_decode(log.split("=== evidence ===\n")[1])[0], log

    def setUp(self):
        if not importlib.util.find_spec("proof.ending"):
            self.fail("the race program has no mode `ending` yet")
        from proof import count_ending, ending
        self.ending, self.count = ending, count_ending.count

    def test_a_right_race_passes_and_wrong_evidence_doesnt(self):
        code, found, log = self.race(GITHUB_ACTIONS="")
        self.assertEqual((code, log.split("=== result ===\n")[1]), (0, "PASS\n"), log[-4000:])
        self.assertRegex(log, r"GitHub's clock says \S+Z, and this machine's says \S+Z")
        ran = re.findall(r"(?m)^\$ warpurse (\w+) .*--task (\w+)", log)
        self.assertEqual(collections.Counter(map(" ".join, ran)), COMMANDS)
        ages = {path.split("/")[2] + word: round((found["start"] + AHEAD - seconds(json.loads(text)["at"])) / 60)
                for path, text in found["before"].items() for word in re.findall("/(claimed|alive)-", path)}
        self.assertEqual(ages, {task + "claimed": 120 for task in ("silent", "late", "waking", "quiet", "done")} | {
            "silentalive": 61, "latealive": 61, "wakingalive": 61, "quietalive": 50})

        kept, lost = functools.partial(Evidence, found, True), functools.partial(Evidence, found, False)
        hour = {"at": stamp(seconds(kept().at) - 3600)}
        for right in kept(), lost(), kept().write(kept().sign, hour, "before", "after"):
            self.assertEqual(self.count(right.e), ([], []))
        late, early = kept(), kept()
        late.rows[4]["started"], early.rows[4]["started"] = found["start"] + 1.1, found["start"] - 0.1
        absent = [kept() for _ in range(3)]
        for wrong, n in zip(absent, (8, 11, kept().winner % 6 + 1)):
            wrong.rows[n - 1].update(checks.absent("machine-%d" % n, "it came 3.0 seconds late"))
        for wrong, reason in ((kept().calm(), "turned away"), *((race, "11 of 12") for race in (late, early, *absent))):
            fails, excuses = self.count(wrong.e)
            self.assertEqual((fails, len(excuses)), ([], 1))
            self.assertIn(reason, excuses[0])
        for number, wrong, *words in failures(kept, lost):
            for change in lambda: wrong, wrong.calm:  # it fails too when it wouldn't have counted
                fails, excuses = self.count(change().e)
                with self.subTest(row=number, words=words):
                    named = [fail for fail in fails if all(re.search(re.escape(word) + r"\b", fail) for word in words)]
                    self.assertTrue(named, "no reason names it: %s" % (fails or excuses or "it passes"))
                    self.assertEqual(excuses, [])

    def test_on_github_no_command_gets_another_clock(self):
        with tempfile.TemporaryDirectory() as root:
            (pathlib.Path(root) / "warpurse").mkdir()
            (pathlib.Path(root) / "warpurse" / "__main__.py").write_text(FAKE)
            code, found, log = self.race(mock.patch.object(checks, "ROOT", pathlib.Path(root)),
                                         mock.patch.object(self.ending, "github_time", time.time),
                                         GITHUB_ACTIONS="true")
        self.assertEqual((code, log.split("=== result ===\n")[1][:5]), (1, "FAIL\n"), log[-4000:])
        self.assertEqual({row["err"] for row in found["machines"] + found["later"]}, {"[None, None, None]\n"})
        self.assertEqual(log.count("took WARPURSE_CLOCK out of the environment"), 13)


if __name__ == "__main__":
    unittest.main()
