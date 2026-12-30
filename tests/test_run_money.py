"""Epic 8's test of task 2: the launcher gives an agent its claim's amount as a limit, and writes down what it cost. The
spec is in specs/epic-8/tasks.md. It takes about 100 seconds, because the clock has to stay silent until a command gives
up. WARPURSE_UNDER_TEST and WARPURSE_CASES work as in test_run.py."""

import contextlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import TASK, Clock
from tests.test_money import Budgets, claimed
from tests.test_run import EVERY, OLD, TAKEOVER, World, runs, said, until

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFG"
# Stands in for Claude Code. It writes down its options and its process number. Then it does what its prompt says, which
# is the last option and a line of Python.
CLAUDE = """#!%s
import json, os, pathlib, signal, subprocess, sys, time
top = pathlib.Path(__file__).parent.parent
with open(top / "options", "a") as file:
    print(json.dumps(sys.argv[1:]), file=file)
(top / "agent").write_text(str(os.getpid()))


def say():
    print((top / "says").read_text(), end="", flush=True)


def wait():
    while top.exists() and not (top / "end").exists():
        time.sleep(0.1)


def leave():
    child = subprocess.Popen(["sleep", "150"], stderr=subprocess.DEVNULL)  # it holds the output open
    (top / "child").write_text(str(child.pid))


exec(sys.argv[-1])
""" % sys.executable
BARRED = ("--max-budget-usd --output-format --input-format --resume -r --continue -c --from-pr --teleport --bg "
          "--background --cloud --remote --environment").split()
CANT_LIMIT = (1, "", '{"error": "can\'t limit this command"}')
CANT_START = (1, "", '{"error": "can\'t start the command"}')
GAVE_UP = '{"error": "gave up", "claim": "%s"}' % OLD
NO_COST = '{"error": "no cost, so the whole amount stays charged"}'


def result(cost, text="done", subtype="success", error="false"):
    """Return what Claude Code prints at its end, as JavaScript writes it. The cost is text."""
    return ('{"type":"result","subtype":"%s","is_error":%s,"num_turns":3,"result":"%s","total_cost_usd":%s,"usage":{}}'
            % (subtype, error, text, cost))


class LastAnswer(Clock):
    """A clock that can be told to give one more answer and then none."""
    last = False

    def now(self):
        self.silent |= self.last
        return super().now()


class Desk(World):
    """A claim with an amount, and a folder with the stand-in and two programs with other names."""

    def __init__(self, top, clock, says):
        super().__init__(top, clock)
        self.clock = clock
        (top / "bin").mkdir()
        for name in "claude", "codex", "my-claude":
            (top / "bin" / name).write_text(CLAUDE)
            (top / "bin" / name).chmod(0o755)
        self.records.env["PATH"] = "%s:%s" % (top / "bin", self.records.env["PATH"])
        (top / "says").write_text(says)

    def amount(self, cents):
        """Give the claim this amount."""
        self.records.git(self.records.seed, "pull", "-q", "origin", "main")
        Budgets.plant(self.records, claimed(TASK[:-1], OLD, 20, cents))
        self.since = self.records.git(self.records.hub, "rev-parse", "main")

    def options(self):
        """Return the options of each agent that was started."""
        file = self.top / "options"
        return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []

    def facts(self):
        """Return how many agents were started, how many started records there are, and the cost that's written down."""
        added, cost = self.records.added(self.since), TASK + "spent-%s.json" % OLD
        return len(self.options()), added.count("/started-"), (
            self.records.read(cost)["cents"] if cost in added else None)


@contextlib.contextmanager
def desk(cents=None, says=""):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, LastAnswer(ahead=3 * 3600) as clock:
        made = Desk(pathlib.Path(top), clock, says)
        try:
            if cents is not None:
                made.amount(cents)
            yield made
        finally:
            made.close()


class RunMoney(unittest.TestCase):
    def case_a(self):
        """One agent prints a lot and leaves a process behind, and another reaches its budget."""
        long = result("1.231", "x" * 200000) + "\n"
        messages = '[{"type":"system","subtype":"init"},%s,%s,{"type":"system","total_cost_usd":9}]\n' % (
            result("1.5"), result("2.2", "Reached maximum budget ($2.25)", "error_max_budget_usd", "true"))
        limit = ["--max-budget-usd", "2.25", "--output-format", "json"]
        with desk(250, long) as one, desk(250, messages) as two:
            work, stop = "time.sleep(%.1f); leave(); say()" % (3.3 * EVERY), "say(); sys.exit(1)"
            began = time.monotonic()
            first, second = one.launch("claude", "-p", work), two.launch("claude", "--verbose", "--print", stop)
            # Compared without showing them, because the output is long.
            code, out, err = said(first)
            most = max(5, int((time.monotonic() - began) / EVERY))  # a busy machine makes the run longer
            self.assertEqual((code, len(out), err), (0, len(long), ""))
            self.assertTrue(out == long, "the output was changed")
            self.assertTrue(runs((one.top / "child").read_text()), "the process that the agent left behind was stopped")
            self.assertEqual(said(second), (1, messages, ""))
            self.assertEqual(one.options(), [limit + ["-p", work]])
            self.assertEqual(two.options(), [limit + ["--verbose", "--print", stop]])
            self.assertIn(one.signs() - 1, range(3, most + 1), "signs in about three intervals, with the first")
            self.assertEqual((one.facts(), two.facts()), ((1, 1, 124), (1, 1, 220)))

    def case_b(self):
        """Commands that can't be limited, amounts that are no limit, and no Claude Code."""
        with desk(250) as it:
            def refused(answer, *agent):
                self.assertEqual(said(it.launch(*agent)), answer, agent)
                self.assertEqual(it.facts(), (0, 0, None), agent)

            for option in BARRED:
                refused(CANT_LIMIT, "claude", "-p", "work", option, "5")
                refused(CANT_LIMIT, "claude", option + "=5", "-p", "work")
            for agent in (("claude", "-pc", "work"), ("claude", "-p", "-dc", "work"), ("claude", "work"),
                          ("codex", "-p", "work"), ("my-claude", "-p", "work"), ("env", "claude", "-p", "work")):
                refused(CANT_LIMIT, *agent)
            for cents in 1, 0, "250", 250.5, None:
                it.amount(cents)
                refused(CANT_LIMIT, "claude", "-p", "work")
            it.amount(250)
            (it.top / "tools").mkdir()
            for tool in "git", "ps", "sh":
                (it.top / "tools" / tool).symlink_to(shutil.which(tool))
            it.records.env["PATH"] = str(it.top / "tools")
            refused(CANT_START, "claude", "-p", "work")

    def case_c(self):
        """The launcher is started twice at once, again while the agent runs, and again after its end."""
        with desk(2, result("0.011")) as it:
            words = "claude", "-p", "wait(); say()"
            both = [it.launch(*words), it.launch(*words)]
            until(lambda: any(launcher.poll() is not None for launcher in both), "neither launcher was refused")
            both.sort(key=lambda launcher: launcher.poll() is None)
            for launcher in both[0], it.launch(*words):
                self.assertEqual(said(launcher), (3, "", '{"refused": "started"}'))
            (it.top / "end").touch()
            self.assertEqual(said(both[1]), (0, result("0.011"), ""))
            self.assertEqual(said(it.launch(*words)), (3, "", '{"refused": "spent"}'))
            self.assertEqual(it.options()[0][:2], ["--max-budget-usd", "0.01"])
            self.assertEqual(it.facts(), (1, 1, 2))

    def case_d(self):
        """The agent is killed by force, or tells no cost that counts."""
        rows = [("os.kill(os.getpid(), 9)", 137, '{"type":"result","total_cost'),
                ("sys.exit(5)", 5, "Execution error\n"), ("sys.exit(5)", 5, ""), ("sys.exit(5)", 5, "2.5"),
                ("sys.exit(5)", 5, '{"type":"result","subtype":"success"}'),
                ("pass", 0, '["2.5",{"type":"assistant","total_cost_usd":2.5}]')]
        rows += [("sys.exit(5)", 5, result(cost)) for cost in ("0", "0.0", "-1.5", '"1.5"', "null", "true", "NaN")]
        for end, code, says in rows:
            with desk(250, says) as it:
                self.assertEqual(said(it.launch("claude", "-p", "say(); " + end)), (code, says, NO_COST))
                self.assertEqual(it.facts(), (1, 1, None), says)

    def case_e(self):
        """A claim without an amount: any program and any option, with the caller's own input and output."""
        talk = "signal.alarm(20); print('ready', flush=True); print(input()); say(); sys.exit(5)"
        with desk(says=result("1.5")) as it:
            for program in "codex", "claude":
                launcher = it.launch(program, "--resume=5", "-pc", talk)
                self.assertEqual(launcher.stdout.readline(), "ready\n")
                self.assertEqual(launcher.communicate("go\n", timeout=60)[0], "go\n" + result("1.5"))
                self.assertEqual(launcher.returncode, 5, "it ends with 142 if the first line came too late")
            self.assertEqual(it.options(), [["--resume=5", "-pc", talk]] * 2)
            self.assertEqual(it.facts(), (2, 0, None))
            self.assertEqual(len(it.records.commits(it.since)), it.signs(), "records other than signs of life")

    def case_f(self):
        """The clock stops answering before start, and in another run before spent."""
        with desk(250) as one, desk(250, result("1.5")) as two:
            one.clock.last = True  # its last answer is for the first sign
            first = one.launch("claude", "-p", "pass", start="as it is")
            second = two.launch("claude", "-p", "wait(); say(); sys.exit(5)", start="as it is")
            until(two.options, "the agent hasn't started")
            two.clock.silent = True
            (two.top / "end").touch()
            self.assertEqual(said(first, 130), (1, "", GAVE_UP))
            self.assertEqual(one.facts(), (0, 0, None))
            self.assertEqual(one.signs(), 1, "the first sign wasn't accepted, so this tested nothing")
            self.assertEqual(said(second, 130), (5, result("1.5"), GAVE_UP))
            self.assertEqual(two.facts(), (1, 1, None))

    def case_g(self):
        """The claim is ended while the agent runs, which has already printed a cost."""
        with desk(250, result("1.5")) as it:
            launcher = it.launch("claude", "-p", "say(); wait()")
            until(it.options, "the agent hasn't started")
            it.next_sign()
            until(lambda: self.lands(it.records, TAKEOVER), "the takeover didn't land")
            self.assertEqual(said(launcher), (3, result("1.5"), '{"refused": "ended"}'))
            self.assertFalse(runs((it.top / "agent").read_text()), "the agent still runs")
            self.assertEqual(it.facts(), (1, 1, None))

    def lands(self, records, planted):
        """Plant records right on top of main, and return whether that worked. A sign of life may land just before."""
        records.git(records.seed, "fetch", "-q", "origin", "main")
        records.git(records.seed, "reset", "-q", "--hard", "FETCH_HEAD")
        with contextlib.suppress(subprocess.CalledProcessError):
            return records.plant(planted)

    def one(self, case):
        """Return what went wrong in a case, or nothing."""
        try:
            getattr(self, "case_" + case.lower())()
        except (AssertionError, subprocess.TimeoutExpired) as error:
            return str(error)[-1500:] or repr(error)

    def test_an_agent_gets_its_amount_and_its_cost_is_written_down(self):
        with ThreadPoolExecutor(len(CASES)) as pool:
            for case, problem in zip(CASES, pool.map(self.one, CASES)):
                with self.subTest(case=case, what=getattr(self, "case_" + case.lower()).__doc__):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
