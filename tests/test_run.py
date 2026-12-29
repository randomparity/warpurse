"""The launcher's one test: it runs an agent's command, and shows signs of life while the command runs. The spec is
specs/epic-7/tasks.md. It takes about 2 minutes, because one sign has to fail by itself first.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try, and WARPURSE_CASES=AC runs only
those cases.
"""

import contextlib
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.records import ROOT, TASK, Clock, Records

CASES = os.environ.get("WARPURSE_CASES") or "ABCDEFGH"
OLD, NEW = "0123456789abcdef", "fedcba9876543210"  # the launcher's claim, and another agent's
CLAIMED = {TASK + "task.json": {}, TASK + "claimed-%s.json" % OLD: {"at": 20, "agent": "old"}}  # 20 minutes ago
TAKEOVER = {TASK + "ended-%s.json" % OLD: {"at": 0, "silent_since": 70, "by": NEW},
            TASK + "claimed-%s.json" % NEW: {"at": 0, "agent": "new"}}
RUN = str(pathlib.Path(ROOT) / "warpurse" / "run.py")
EVERY = 3  # seconds between signs in this test
# Starts the launcher with a short interval and a short wait for an agent that has to stop.
QUICK = """import importlib.util, sys
spec = importlib.util.spec_from_file_location("run", %r)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
if run.EVERY != 900 or run.GRACE != 30:
    sys.exit("it has %%s seconds between signs and %%s to stop, not 900 and 30" %% (run.EVERY, run.GRACE))
run.EVERY, run.GRACE = %d, 2
sys.exit(run.main())
""" % (RUN, EVERY)
# An agent that starts a process in a session of its own. Both write down who they are, and work until they're told to
# end. Either the child alone ignores SIGTERM or both do.
AGENT = """import os, pathlib, signal, subprocess, sys, time
notes, deaf, me = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
if me in deaf:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if me == "agent":
    subprocess.Popen([sys.executable, __file__, str(notes), deaf, "child"], start_new_session=True)
(notes / (me + ".new")).write_text(str(os.getpid()))
(notes / (me + ".new")).rename(notes / me)
while not (notes / "end").exists():
    time.sleep(0.1)
sys.exit(7)
"""
TYPIST = """import signal
print("Ctrl-C works as usual:", signal.getsignal(signal.SIGINT) is signal.default_int_handler, flush=True)
signal.signal(signal.SIGINT, lambda *_: print("interrupted", flush=True))
print("got", input(), flush=True)
print("got", input(), flush=True)
raise SystemExit(6)
"""


def until(true, what, seconds=40):
    """Wait until something is true, and return it."""
    end = time.monotonic() + seconds
    while not (found := true()):
        if time.monotonic() > end:
            raise AssertionError("after %d seconds: %s" % (seconds, what))
        time.sleep(0.1)
    return found


def runs(pid):
    """Whether a process is still there, and not only its exit code."""
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and state[0] != "Z"


class World:
    """A records repo with one claim, an agent, and a folder where the launcher is started. That folder has files that
    would break the launcher if it used them."""

    def __init__(self, top, clock):
        self.top, self.records, self.children = top, Records(top, clock), []
        self.since = self.records.plant(CLAIMED)
        (top / "project" / "warpurse").mkdir(parents=True)
        (top / "project" / "warpurse" / "__init__.py").touch()
        (top / "project" / "secrets.py").write_text("raise SystemExit('this is the wrong secrets.py')\n")
        for name, text in ("quick.py", QUICK), ("agent.py", AGENT), ("typist.py", TYPIST):
            (top / name).write_text(text)

    def launch(self, *agent, start="quick.py", before=(), **more):
        words = [*before, sys.executable, RUN if start == "as it is" else str(self.top / start), "--records",
                 str(self.records.clone), "--project=toy", "--epic=e1", "--task=t1", "--claim=" + OLD, "--", *agent]
        self.children.append(subprocess.Popen(words, cwd=self.top / "project", env=self.records.env, text=True,
                                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                              **more))
        return self.children[-1]

    def launch_agent(self, deaf):
        """Start the launcher with the agent, and return it with the process numbers of the agent and its child."""
        launcher = self.launch(sys.executable, str(self.top / "agent.py"), str(self.top), deaf, "agent")
        return launcher, *(int(until(lambda: (self.top / name).exists() and (self.top / name).read_text(),
                                     "the %s hasn't started" % name)) for name in ("agent", "child"))

    def signs(self):
        return len(re.findall("^A %salive-%s-[a-z0-9]+.json$" % (TASK, OLD), self.records.added(self.since), re.M))

    def next_sign(self, seconds=40):
        """Wait until one more sign has landed."""
        before = self.signs()
        until(lambda: self.signs() > before, "no other sign of life has landed", seconds)

    def close(self):
        """Let nothing of this case run on."""
        (self.top / "end").touch()
        for file in self.top / "agent", self.top / "child":
            if file.exists():
                with contextlib.suppress(ProcessLookupError):
                    os.kill(int(file.read_text()), signal.SIGKILL)
        for child in self.children:
            child.kill()
            child.communicate()


def said(launcher, seconds=60):
    """Wait for the launcher's end, and return its exit code, its stdout and the last line of its stderr."""
    out, err = launcher.communicate(timeout=seconds)
    return launcher.returncode, out, (err.strip().splitlines() or [""])[-1]


class Run(unittest.TestCase):
    def no_more_signs(self, world, after):
        time.sleep(1)  # a sign that was under way may land
        before = world.signs()
        time.sleep(2.5 * EVERY)
        self.assertEqual(world.signs(), before, "a sign of life landed after " + after)

    def case_a(self, world, clock):
        """An agent works, and ends by itself."""
        look = "git --git-dir='%s' ls-tree --name-only main %s | grep -c alive- > '%s/seen'; " % (
            world.records.hub, TASK, world.top)
        launcher = world.launch("sh", "-c", look + 'read line; echo "$line"; exit 5', start="as it is")
        self.assertEqual(launcher.communicate("a line\n", timeout=60)[0], "a line\n")
        self.assertEqual(launcher.returncode, 5, "the agent's own exit code is 5")
        self.assertEqual((world.top / "seen").read_text(), "1\n", "signs that had landed when the agent started")
        self.assertEqual(world.signs(), 1)
        launcher = world.launch("sh", "-c", look + 'read line; echo "$line"; sleep %.1f; exit 5' % (3.3 * EVERY))
        out, err = launcher.communicate("a line\n", timeout=60)
        self.assertEqual((launcher.returncode, out), (5, "a line\n"), err[-600:])
        self.assertEqual((world.top / "seen").read_text(), "2\n", "signs that had landed when the agent started")
        self.assertIn(world.signs() - 1, (3, 4, 5), "signs in about three intervals, with the first")
        self.no_more_signs(world, "the agent's end")

    def case_b(self, world, clock):
        """Launcher and agent are frozen, and another agent takes the task meanwhile."""
        launcher, *pids = world.launch_agent("agent, child")
        world.next_sign()
        for pid in launcher.pid, *pids:
            os.kill(pid, signal.SIGSTOP)
        time.sleep(1)
        world.records.git(world.records.seed, "pull", "-q", "origin", "main")
        world.records.plant(TAKEOVER)
        for pid in launcher.pid, *pids:
            os.kill(pid, signal.SIGCONT)
        self.assertEqual(said(launcher), (3, "", '{"refused": "ended"}'))
        self.assertEqual(list(map(runs, pids)), [False, False], "whether the agent and its child still run")

    def case_c(self, world, clock):
        """The first sign isn't accepted."""
        clock.silent = True
        launcher = world.launch("touch", str(world.top / "started"), start="as it is")
        self.assertEqual(said(launcher, 130), (1, "", '{"error": "gave up", "claim": "%s"}' % OLD))
        clock.silent = False
        world.records.plant(TAKEOVER)
        launcher = world.launch("touch", str(world.top / "started"), start="as it is")
        self.assertEqual(said(launcher), (3, "", '{"refused": "ended"}'))
        self.assertFalse((world.top / "started").exists(), "the agent was started")

    def case_d(self, world, clock):
        """The agent finishes its task and works on."""
        looks = world.top / "looks"  # one line for each time a command looks at GitHub from the launcher's clone
        (world.top / "look").write_text("#!/bin/sh\necho >> '%s'\nexec git-upload-pack \"$@\"\n" % looks)
        (world.top / "look").chmod(0o755)
        world.records.git(world.records.clone, "config", "remote.origin.uploadpack", "'%s'" % (world.top / "look"))
        launcher, *_ = world.launch_agent("child")
        finished = world.records.run("finish", "--claim=" + OLD, "--commit=" + "c" * 40, clone=world.records.seed)
        self.assertEqual(finished[0], 0, finished)
        time.sleep(1.5 * EVERY)  # the next sign is told that the task is finished
        before = looks.read_text()
        self.assertGreater(len(before), 1, "the launcher never looked, so this tested nothing")
        time.sleep(2.5 * EVERY)
        self.assertEqual(looks.read_text(), before, "it still sends signs for a finished task")
        self.assertIsNone(launcher.poll(), "the launcher ended before its agent")
        (world.top / "end").touch()
        self.assertEqual(said(launcher), (7, "", ""))
        self.assertIn("finished-", world.records.commits(world.since)[-1][0], "nothing lands after the finish")

    def case_e(self, world, clock):
        """One sign gets no answer."""
        launcher, agent, _ = world.launch_agent("child")
        clock.silent = True
        time.sleep(EVERY + 95)  # the sign that starts in the first few seconds gives up after 90
        clock.silent = False
        self.assertTrue(runs(agent), "the agent was stopped")
        world.next_sign()
        world.next_sign()
        (world.top / "end").touch()
        self.assertEqual(said(launcher)[:2], (7, ""))

    def case_f(self, world, clock):
        """Somebody stops the launcher."""
        for what in signal.SIGTERM, signal.SIGHUP:
            launcher, *pids = world.launch_agent("child")
            os.kill(launcher.pid, what)
            self.assertEqual(said(launcher)[:2], (143, ""), what)
            self.assertEqual(list(map(runs, pids)), [False, False], "whether the agent and its child still run")
            for name in "agent", "child":
                (world.top / name).unlink()

    def case_g(self, world, clock):
        """The agent is killed by force, and in another run the launcher too."""
        launcher, agent, child = world.launch_agent("child")
        world.next_sign()
        os.kill(agent, signal.SIGKILL)
        self.assertEqual(launcher.wait(30), 137)  # its output stays open for as long as the child runs
        self.no_more_signs(world, "the agent was killed")
        os.kill(child, signal.SIGKILL)
        for name in "agent", "child":
            (world.top / name).unlink()
        launcher, agent, _ = world.launch_agent("child")
        world.next_sign()
        os.kill(launcher.pid, signal.SIGKILL)
        os.kill(agent, signal.SIGKILL)
        self.no_more_signs(world, "the launcher and the agent were killed")

    def case_h(self, world, clock):
        """The agent uses the terminal."""
        terminal = "import os, pty, sys; sys.exit(os.waitstatus_to_exitcode(pty.spawn(sys.argv[1:])))"
        with open(world.top / "screen", "w+b") as screen:
            launcher = subprocess.Popen(
                [sys.executable, "-c", terminal, sys.executable, str(world.top / "quick.py"), "--records",
                 str(world.records.clone), "--project=toy", "--epic=e1", "--task=t1", "--claim=" + OLD, "--",
                 sys.executable, str(world.top / "typist.py")],
                cwd=world.top, env=world.records.env, stdin=subprocess.PIPE, stdout=screen, stderr=screen)
            world.children.append(launcher)

            def shown(text):
                until(lambda: text in (world.top / "screen").read_text(errors="replace"),
                      "there's no %r in the terminal" % text)

            for keys, answer in ("", "Ctrl-C works as usual: True"), ("one\n", "got one"), ("\x03", "interrupted"):
                launcher.stdin.write(keys.encode())
                launcher.stdin.flush()
                shown(answer)
            world.next_sign()
            launcher.stdin.write(b"two\n")
            launcher.stdin.flush()
            shown("got two")
            self.assertEqual(launcher.wait(30), 6)

    def one(self, case):
        """Return what went wrong in a case, or nothing."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top, Clock(ahead=3 * 3600) as clock:
            world = World(pathlib.Path(top), clock)
            try:
                getattr(self, "case_" + case.lower())(world, clock)
            except (AssertionError, subprocess.TimeoutExpired) as error:
                return str(error)[-1500:] or repr(error)
            finally:
                world.close()

    def test_an_agent_shows_signs_of_life_while_it_runs(self):
        self.assertTrue(os.path.exists(RUN), "there's no launcher yet")
        with ThreadPoolExecutor(len(CASES)) as pool:
            for case, problem in zip(CASES, pool.map(self.one, CASES)):
                with self.subTest(case=case, what=getattr(self, "case_" + case.lower()).__doc__):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
