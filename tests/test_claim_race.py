"""Task 1's one test: eight copies of the claim command go for one free task. The spec is specs/epic-2/tasks.md.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from proof import count

ROOT = os.environ.get("WARPURSE_UNDER_TEST") or pathlib.Path(__file__).resolve().parent.parent
TASK = "toy/e1/t1"
CLAIMED = ("toy/e1/t10", "toy/e10/t1", "toy-2/e1/t1")  # every name starts like the free task's

# Puts one unrelated record on main, however busy main is.
LAND = """#!/bin/sh
export GIT_DIR=. GIT_INDEX_FILE="./index-$COPY-$PUSH"
name="unrelated/e1/t$COPY-$PUSH/task.json"
blob=$(echo '{}' | git hash-object -w --stdin)
until
  main=$(git rev-parse refs/heads/main)
  git read-tree "$main"
  git update-index --add --cacheinfo "100644,$blob,$name"
  git update-ref refs/heads/main "$(git commit-tree -p "$main" -m "add $name" "$(git write-tree)")" "$main"
do :; done
echo "$name" >> landed
"""
# Each clone's pushes to origin run this in place of git-receive-pack. A copy's second push loses to a record that
# lands just before the push connects.
RECEIVE = """#!/bin/sh
export COPY="$1"
cd "$2" || exit
echo >> "pushes-$COPY"
export PUSH=$(($(wc -l < "pushes-$COPY")))
[ "$PUSH" -ne 2 ] || ./land >&2
exec git-receive-pack .
"""
# The repo runs this while it's receiving a push. A copy's first push waits for the other copies' first ones, for up
# to ten seconds, and then loses to a record that lands before the push is let in.
PRE_RECEIVE = """#!/bin/sh
[ -n "$PUSH" ] || { echo "the test needs pushes to go to the clone's origin" >&2; exit 1; }
[ "$PUSH" -eq 1 ] || exit 0
touch "arrived-$COPY"
tries=0
until [ "$(ls arrived-* | wc -l)" -ge 8 ] || [ "$tries" -ge 100 ]; do sleep 0.1; tries=$((tries + 1)); done
unset GIT_QUARANTINE_PATH GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
./land
"""


class ClaimRace(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.hub = self.folder / "hub.git"
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.git(self.folder, "init", "-q", "--bare", "-b", "main", str(self.hub))
        for name, script in (("land", LAND), ("receive", RECEIVE), ("hooks/pre-receive", PRE_RECEIVE)):
            (self.hub / name).write_text(script)
            (self.hub / name).chmod(0o755)
        self.configure(self.hub)
        records = {task + "/task.json": "{}\n" for task in (TASK, *CLAIMED)}
        records.update({task + "/claimed-0123456789ab.json": '{"at": "2026-12-28T12:00:00Z", "agent": "earlier"}\n'
                        for task in CLAIMED})
        seed = self.folder / "seed"
        self.git(self.folder, "init", "-q", str(seed))
        self.configure(seed)
        for path, text in records.items():
            (seed / path).parent.mkdir(parents=True, exist_ok=True)
            (seed / path).write_text(text)
        self.git(seed, "add", "-A")
        self.git(seed, "commit", "-q", "-m", "the toy projects")
        self.git(seed, "push", "-q", "--receive-pack=PUSH=0 git-receive-pack", str(self.hub), "HEAD:main")
        self.clones = [self.clone("copy%d" % n) for n in range(count.MACHINES)]
        for number, clone in enumerate(self.clones):
            self.git(clone, "config", "remote.origin.receivepack", "'%s' %d" % (self.hub / "receive", number))

    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, text=True, errors="replace",
                              stdout=subprocess.PIPE).stdout

    def configure(self, repo):
        for name, value in (("user.name", "race"), ("user.email", "race@example.invalid"), ("gc.auto", "0")):
            self.git(repo, "config", name, value)

    def clone(self, name):
        self.git(self.folder, "clone", "-q", str(self.hub), name)
        self.configure(self.folder / name)
        return self.folder / name

    def start(self, number):
        """Start one copy. Its row also holds the running process, until finish() takes it out."""
        project, epic, task = TASK.split("/")
        agent = "agent-%d" % (number % 4)  # two copies to each name
        return {"agent": agent, "problem": "", "started": time.time(), "process": subprocess.Popen(
            [sys.executable, "-m", "warpurse", "claim", "--records", str(self.clones[number]), "--project", project,
             "--epic", epic, "--task", task, "--agent", agent],
            cwd=ROOT, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, errors="replace", start_new_session=True)}

    def finish(self, row):
        process = row.pop("process")
        try:
            out, err = process.communicate(timeout=count.LIMIT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)  # with the git it may have started
            out, err = process.communicate()
            row["problem"] = "it was still running after %d seconds" % count.LIMIT
        return dict(row, code=process.returncode, out=out, err=err)

    def test_one_of_eight_gets_the_task_and_the_others_are_told_its_taken(self):
        def on_hub(*args):
            return self.git(self.hub, *args)

        before, start = on_hub("rev-parse", "main").strip(), time.time()
        rows = [self.start(number) for number in range(count.MACHINES)]
        with ThreadPoolExecutor(count.MACHINES) as pool:
            rows = list(pool.map(self.finish, rows))
        if any(map(count.missing, rows)):
            self.fail("there's no claim command yet: " + rows[0]["err"].strip())
        after, landed = on_hub("rev-parse", "main").strip(), self.hub / "landed"
        landed = landed.read_text().split() if landed.exists() else []
        fails, _ = count.count(rows, start, TASK, count.files(on_hub, before), count.files(on_hub, after),
                               count.history(on_hub, before, after), landed)  # the setup sees to the collisions
        if fails:
            self.fail("the race failed:\n" + "\n".join(fails) + "\n\nWhat git said to one copy:\n" + rows[0]["err"])


if __name__ == "__main__":
    unittest.main()
