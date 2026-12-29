"""Task 2's one test: the claim command loses the reply to its push, or never gets one. The spec is
specs/epic-2/tasks.md. It takes about 90 seconds, which is how long case D has to last.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try, and WARPURSE_CASES=AC runs
only those cases.
"""

import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

ROOT = os.environ.get("WARPURSE_UNDER_TEST") or pathlib.Path(__file__).resolve().parent.parent
CASES = os.environ.get("WARPURSE_CASES") or "ABCD"
LIMIT = 100  # seconds
TASK = "toy/e1/t1/"
OTHER = "claimed-0123456789ab.json"  # another run's claim

# A hook in the records repo. On the first push it kills the git that's receiving, so no reply is ever sent. In case A
# that's as soon as main has moved: a post-receive hook would be too late, because git has replied by then.
HOOK = """#!/bin/sh
[ ! -e lost ] && %s || exit 0
touch lost
kill -9 $PPID
"""
LAND = "(unset GIT_QUARANTINE_PATH GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES; " \
       "git update-ref refs/heads/main refs/other/run)"
HOOKS = {"A": ("reference-transaction", '[ "$1" = committed ]'), "B": ("pre-receive", LAND),
         "C": ("pre-receive", "true")}
MINE = ({"claim": "TOKEN"}, 0, "claimed-TOKEN.json", "this-run")
RIGHT = {  # what happens, the right answer, its exit code, and the claim record that main then holds, with its agent
    "A": ("the claim arrived, then the connection dropped", *MINE),
    "B": ("another run's claim landed, then the connection dropped", {"refused": "taken"}, 3, OTHER, "other"),
    "C": ("the connection dropped before the claim arrived", *MINE),
    "D": ("the repo's address never answers", {"error": "gave up", "claim": "TOKEN"}, 1, None, None)}


class LostReply(unittest.TestCase):
    def git(self, folder, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=folder,
                              env=self.env, check=True, text=True, stdout=subprocess.PIPE).stdout

    def run_case(self, case):
        """Return what's wrong with one copy's answer, or nothing."""
        folder = self.folder / case
        hub, seed, clone = folder / "hub.git", folder / "seed", folder / "clone"
        self.git(self.folder, "init", "-q", "--bare", "-b", "main", str(hub))
        self.git(folder, "init", "-q", str(seed))
        (seed / TASK).mkdir(parents=True)
        for name, text, ref in (("task.json", "{}\n", "refs/heads/main"),
                                (OTHER, time.strftime('{"at": "%Y-%m-%dT%H:%M:%SZ", "agent": "other"}\n',
                                                      time.gmtime()), "refs/other/run")):
            (seed / TASK / name).write_text(text)
            self.git(seed, "add", "-A")
            self.git(seed, "commit", "-q", "-m", name)
            self.git(seed, "push", "-q", str(hub), "HEAD:" + ref)
        self.git(folder, "clone", "-q", "-c", "user.name=t", "-c", "user.email=t@example.invalid", str(hub), str(clone))
        with socket.create_server(("127.0.0.1", 0), backlog=100) as silent:  # it connects, and nobody ever answers
            if case == "D":
                self.git(clone, "remote", "set-url", "origin", "git://127.0.0.1:%d/hub.git" % silent.getsockname()[1])
            else:
                hook = hub / "hooks" / HOOKS[case][0]
                hook.write_text(HOOK % HOOKS[case][1])
                hook.chmod(0o755)
            command = [sys.executable, "-m", "warpurse", "claim", "--records", str(clone), "--project", "toy",
                       "--epic", "e1", "--task", "t1", "--agent", "this-run"]
            started = time.monotonic()
            with (folder / "out").open("w") as out, (folder / "err").open("w") as err:
                try:
                    code = subprocess.run(command, cwd=ROOT, env=self.env, stdin=subprocess.DEVNULL, stdout=out,
                                          stderr=err, timeout=LIMIT).returncode
                except subprocess.TimeoutExpired:
                    return "it was still running after %d seconds" % LIMIT
            took = time.monotonic() - started
            left = self.left_running(silent) if case == "D" else ""
        out, err = (folder / "out").read_text().strip(), (folder / "err").read_text(errors="replace")
        happened, answer, right_code, record, agent = RIGHT[case]
        # Every file that was ever added to main, changed or removed, oldest first.
        log = self.git(hub, "log", "--reverse", "-m", "--first-parent", "--format=", "--name-status", "main").split()
        saw = "%s, and %.1f seconds after it started it ended with exit code %d and %s. Main's log: %s. " \
              "Git said:\n%s" % (happened, took, code, out or "no answer", " ".join(log), err)
        if case != "D" and (not (hub / "lost").exists() or "rejected]" in err):
            return "no reply was lost, so this tested nothing: " + saw
        try:
            got = json.loads(out.split("\n")[-1])
        except ValueError:
            got = None
        token = str(got.get("claim")) if isinstance(got, dict) else ""
        right = {key: value.replace("TOKEN", token) for key, value in answer.items()}
        if (got, code) != (right, right_code) or "claim" in answer and not re.fullmatch("[a-z0-9]{12,}", token):
            return "the right answer is %s with exit code %d, but %s" % (json.dumps(answer), right_code, saw)
        path = record and TASK + record.replace("TOKEN", token)
        if log != ["A", TASK + "task.json"] + (["A", path] if record else []):
            return "after that answer, main should have got %s and nothing else: %s" % (path or "no claim", saw)
        if record and json.loads(self.git(hub, "show", "main:" + path)).get("agent") != agent:
            return "the claim record names the wrong agent: " + saw
        return left

    def left_running(self, silent):
        """A git that's still running holds its connection open."""
        silent.settimeout(1)
        tried = False
        while True:
            try:
                connection = silent.accept()[0]
            except TimeoutError:
                return "" if tried else "it never tried the repo's address, so this tested nothing"
            tried = True
            connection.settimeout(5)
            try:
                with connection, connection.makefile("rb") as sent:
                    sent.read()  # until the other end closes
            except TimeoutError:
                return "it left a git command running"

    def test_after_a_lost_reply_it_looks_again(self):
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.assertLessEqual(set(CASES), set(RIGHT), "WARPURSE_CASES holds letters from A to D")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, ThreadPoolExecutor(4) as pool:
            self.folder = pathlib.Path(folder)
            for case, problem in zip(CASES, pool.map(self.run_case, CASES)):
                with self.subTest(case=case):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
