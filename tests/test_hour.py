"""Epic 7, task 2's one test: the hour runs on one machine, twenty times as fast. The spec is specs/epic-7/tasks.md.
It takes about 4 minutes.

MODE=hour in proof/run.py plays it. What the test needs from proof/hour.py:

- main(number) plays one machine. Machine 0 is the other agent, and prints every commit and record at the end.
- MINUTE, CLOCK and LAUNCHER say how long a minute is, whose clock counts and which command starts the launcher.
- Each fact is one line of the log: ">> " and then JSON. Each one below has the time by GitHub's clock in "github",
  written as in the records. "what" names a step of a machine with a launcher, which is there once:
  - "claimed", minute 0: the claim's exit "code" and its "answer", the text that it printed.
  - "killed" on machines 5 to 8 and "froze" on 9 to 12, minute 5: right after it was done.
  - "woke" on machines 9 to 12, minute 70: right after it was done.
  - "ended", once the launcher has: its exit "code", its "stderr", its "stdout", and "processes": for the "launcher",
    the "agent" and the "second" process a text, with "gone" in it for one that ended.
  A fact about the other agent has "round" (50, 64 or 75) instead, and "task", "code" and "answer" for one claim.
- The launcher, the agent and the second process each have "--task tN" on their command line. The last two have the word
  agent or second right after standin.py.

What it asks beyond the spec:

- Which machine plays which part: 1 to 4 work to the end, on 5 and 6 only the agent is killed, on 7 and 8 the launcher
  too, and 9 to 12 are frozen. Machine N has task tN.
- The second process is frozen along with the launcher and the agent.
- The toy project's name starts with h.
- The agent ends with code 7. After the finish command's answer it prints "finish ended with N", its exit code.
- main removes WARPURSE_CLOCK from its own environment, so that on GitHub only GitHub's clock counts.
"""

import calendar
import contextlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from proof import checks, hour, run
from tests.local_github import REPO, LocalGitHub
from tests.records import Clock
from warpurse import __main__ as commands
from warpurse import run as launcher

SPEED, MINUTE = 20, 3  # a minute lasts 3 seconds
ROOT = pathlib.Path(checks.ROOT)
# The real launcher with a sign every 15 fast minutes. For task 12 it's a broken one: it says that its claim has ended,
# but leaves the agent running. The log has to show that.
QUICK = """import sys
sys.path.insert(0, %r)
from warpurse import run
run.EVERY = %d
if "t12" in sys.argv:
    run.stop = lambda agent: None
sys.exit(run.main())
""" % (str(ROOT), 15 * MINUTE)
# In minutes. A fact comes after its step, and one round is up to twelve claims, one after the other.
EARLY, LATE, ROUND = 0.5, 3, 6
TAKEN, FINISHED = '{"refused": "taken"}', '{"refused": "finished"}'


class FastClock(Clock):
    def __init__(self):
        self.began = time.time()
        super().__init__()

    def now(self):
        return self.began + (time.time() - self.began) * SPEED


def seconds(text):
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


def running(folder):
    """The state of every launcher, agent and second process of this rehearsal by task, as ps tells it."""
    found, ps = {}, subprocess.run(["ps", "-A", "-ww", "-o", "stat=,args="], capture_output=True, text=True).stdout
    for line in ps.splitlines():
        who = re.search(r"quick\.py()", line) or re.search(r"standin\.py (agent|second) ", line)
        task = re.search("--task (t[0-9]+)( |$)", line)
        if who and task and folder + "/" in line and line[0] != "Z":
            found.setdefault(task[1], {})[who[1] or "launcher"] = "frozen" if line[0] == "T" else "runs"
    return found


def clear(folder):
    """Leave nothing running that has this folder on its command line."""
    ps = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,args="], capture_output=True, text=True).stdout
    for line in ps.splitlines():
        if folder + "/" in line:
            with contextlib.suppress(ProcessLookupError):
                os.kill(int(line.split()[0]), signal.SIGKILL)


class Hour(unittest.TestCase):
    def test_on_github_nothing_is_shortened(self):
        self.assertEqual((hour.MINUTE, hour.CLOCK, launcher.EVERY, commands.SILENT), (60, None, 900, 3600))
        self.assertEqual(list(hour.LAUNCHER), [sys.executable, str(ROOT / "warpurse" / "run.py")])
        with mock.patch.dict("os.environ", WARPURSE_CLOCK="http://127.0.0.1:9/", MODE="hour", MACHINE="1"), \
                mock.patch.object(checks, "Machine", side_effect=OSError("no records here")), \
                contextlib.redirect_stdout(None):
            run.main()
            self.assertNotIn("WARPURSE_CLOCK", os.environ, "another clock than GitHub's could count")

    def test_the_hour_goes_as_planned(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, FastClock() as clock, \
                contextlib.ExitStack() as stack:
            local, self.logs = LocalGitHub(folder), {number: [] for number in range(13)}
            quick = pathlib.Path(folder) / "quick.py"
            stack.callback(clear, folder)
            stack.enter_context(mock.patch.object(tempfile, "tempdir", folder))  # where the machines have their files
            quick.write_text(QUICK)

            def say(text):
                self.logs[int(threading.current_thread().name)].append(text)

            for patch in (*local.patches(), mock.patch.object(checks, "say", say), mock.patch.multiple(
                    hour, say=say, MINUTE=MINUTE, CLOCK=clock.address, LAUNCHER=(sys.executable, str(quick)))):
                stack.enter_context(patch)
            self.git = local.git(local.bare(REPO + "-claims"))
            machines = [threading.Thread(target=hour.main, args=(n,), name=str(n), daemon=True) for n in self.logs]
            for machine in machines:
                machine.start()
            with self.subTest("the processes after minute 5"):  # whatever it finds, the machines play on to the end
                self.after_minute_5(clock, folder)
            for machine in machines:
                machine.join(330)
                self.assertFalse(machine.is_alive(), "machine %s never ended" % machine.name)
            self.facts = {number: [json.loads(line[3:]) for text in log for line in text.split("\n")
                                   if line.startswith(">> ")] for number, log in self.logs.items()}
            self.start = min(seconds(json.loads(self.git("show", "main:" + path))["at"]) for path in self.git(
                "ls-tree", "-r", "--name-only", "main").split() if re.match("h.*/claimed-", path))
            for check in self.steps, self.launchers, self.the_other_agent, self.records, self.the_whole_log:
                with self.subTest(check.__name__):
                    check()

    def after_minute_5(self, clock, folder):
        """Halfway minute 7, look at the processes without the program's help."""
        end = time.time() + 60
        while not (first := re.findall("^h.*/claimed-.*", self.git("ls-tree", "-r", "--name-only", "main"), re.M)):
            self.assertLess(time.time(), end, "no task was claimed")
            time.sleep(0.2)
        claimed = seconds(json.loads(self.git("show", "main:" + first[0]))["at"])
        time.sleep(max(0, (claimed + 7.5 * 60 - clock.now()) / SPEED))
        found = running(folder)
        for number in range(1, 13):
            state = found.get("t%d" % number, {})
            if number in (5, 6):
                self.assertNotIn("agent", state, number)
            elif number in (7, 8):
                self.assertFalse({"agent", "launcher"} & set(state), (number, state))
            else:
                what = "frozen" if number > 8 else "runs"
                self.assertEqual(state, dict.fromkeys(("launcher", "agent", "second"), what), number)

    def fact(self, number, what):
        """The one fact with this name in a machine's log."""
        found = [fact for fact in self.facts[number] if fact["what"] == what]
        self.assertEqual(len(found), 1, "machine %d's facts called %s" % (number, what))
        return found[0]

    def on_time(self, fact, minute, late=LATE):
        """GitHub's time of a fact fits the plan's minute. Minute 0 is the time in the first claim's record."""
        passed = (seconds(fact["github"]) - self.start) / 60
        self.assertTrue(minute - (EARLY if minute else 0) <= passed <= minute + late, (minute, passed, fact))

    def steps(self):
        """What was done on each machine, and when."""
        for number in range(1, 13):
            with self.subTest(machine=number):
                claimed = self.fact(number, "claimed")
                self.assertEqual((claimed["code"], list(json.loads(claimed["answer"]))), (0, ["claim"]))
                self.on_time(claimed, 0)
                if number > 4:
                    self.on_time(self.fact(number, "killed" if number < 9 else "froze"), 5)
                if number > 8:
                    self.on_time(self.fact(number, "woke"), 70)
                self.on_time(self.fact(number, "ended"), 72 if number < 5 else 5 if number < 9 else 70)

    def launchers(self):
        """What each launcher ended with, and what it left behind."""
        for number in range(1, 13):
            with self.subTest(machine=number):
                fact = self.fact(number, "ended")
                gone = {who for who, state in fact["processes"].items() if "gone" in state}
                self.assertEqual(set(fact["processes"]), {"launcher", "agent", "second"})
                self.assertLessEqual({"launcher", "agent"} if number < 12 else {"launcher"}, gone)
                if number < 5:
                    self.assertEqual((fact["code"], len(gone)), (7, 3))
                    self.assertNotIn("refused", fact["stderr"])  # Git's own words about the finish may be there
                    self.assertRegex(fact["stdout"], r'^\{"finished": .*\}\nfinish ended with 0\n$')
                elif number < 7:
                    self.assertEqual((fact["code"], fact["stderr"]), (137, ""))
                elif number < 9:
                    self.assertEqual(fact["code"], -9)
                else:
                    self.assertEqual((fact["code"], fact["stderr"].strip()), (3, '{"refused": "ended"}'))
                    self.assertEqual(len(gone), 3 if number < 12 else 1, fact["processes"])

    def the_other_agent(self):
        """Its answers in all three rounds."""
        for minute, numbers in (50, range(1, 13)), (64, range(1, 13)), (75, range(1, 5)):
            with self.subTest(round=minute):
                played = [fact for fact in self.facts[0] if fact.get("round") == minute]
                facts = {fact["task"]: (fact["code"], fact["answer"]) for fact in played}
                self.assertEqual(set(facts), {"t%d" % number for number in numbers})
                for fact in played:
                    self.on_time(fact, minute, ROUND)
                for number in numbers:
                    code, answer = facts["t%d" % number]
                    if minute == 64 and number > 4:
                        self.assertEqual((code, list(json.loads(answer))), (0, ["claim"]), number)
                    else:
                        self.assertEqual((code, answer), (3, FINISHED if minute == 75 else TAKEN), number)

    def records(self):
        """What's in the records, and in which commits."""
        commits = [set(text.split()) for text in self.git(
            "log", "--name-only", "--no-renames", "--format=%x00", "main").split("\0")]
        paths = [path for path in self.git("ls-tree", "-r", "--name-only", "main").split() if path.startswith("h")]
        self.assertEqual({path.split("/")[2] for path in paths}, {"t%d" % number for number in range(1, 13)})
        for number in range(1, 13):
            mine = [path for path in paths if "/t%d/" % number in path]
            kinds = [path.split("/")[3].split("-")[0] for path in mine]
            with self.subTest(task=number):
                if number > 4:
                    self.assertEqual(sorted(kinds), ["alive", "claimed", "claimed", "ended", "task.json"])
                    end = next(path for path in mine if "/ended-" in path)
                    new = "claimed-%s.json" % json.loads(self.git("show", "main:" + end))["by"]
                    self.assertIn({end, end.rsplit("/", 1)[0] + "/" + new}, commits)
                    continue
                self.assertEqual(sorted(set(kinds)), ["alive", "claimed", "finished", "task.json"])
                times = sorted(seconds(json.loads(self.git("show", "main:" + path))["at"]) for path in mine
                               if "/alive-" in path)
                self.assertEqual(len(times), 5)
                for one, two in zip(times, times[1:]):
                    self.assertTrue(12 * 60 <= two - one <= 19 * 60, "%s seconds between two signs" % (two - one))

    def the_whole_log(self):
        """Machine 0's log has every commit and every record in full."""
        log = "\n".join(self.logs[0])
        for path in self.git("ls-tree", "-r", "--name-only", "main").split():
            if path.startswith("h"):
                self.assertIn("%s %s" % (path, self.git("show", "main:" + path)), log)
                self.assertIn(self.git("log", "--format=%H", "main", "--", path), log)
                self.assertIn("A\t" + path, log)


if __name__ == "__main__":
    unittest.main()
