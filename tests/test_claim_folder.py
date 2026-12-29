"""A claim changes nothing in the folder it's given. This was task 1 of epic 3, and its spec is on the branch
claude/project-thread-lvg07t, in specs/epic-3/tasks.md.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.test_claim_race import ROOT

LIMIT = 30  # seconds. No push is turned away here and no reply is lost, so the first try has to do
TASK = "toy/e1/t1/"
CASES = {"A": "its .git points at another project, whose origin has no such task",
         "B": "its .git points at a clone of the records with work in progress",
         "C": "the same as B, but through a symlink, and with an index.lock left behind",
         "D": "a sparse clone that hides the task's folder"}


class ClaimFolder(unittest.TestCase):
    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, text=True,
                              stdout=subprocess.PIPE).stdout

    def make(self, case, top):
        """Return the origin, a clone of it with work in progress, and the folder to claim in."""
        hub, clone, folder = top / "hub.git", top / "clone", top / "folder"
        self.git(top, "init", "-q", "-b", "main", str(clone))
        for path in ["notes", "other/file"] + [TASK + "task.json"] * (case != "A"):
            (clone / path).parent.mkdir(parents=True, exist_ok=True)
            (clone / path).write_text("{}\n")
        self.git(clone, "add", "-A")
        self.git(clone, "commit", "-q", "-m", "what origin has")
        self.git(top, "clone", "-q", "--bare", str(clone), str(hub))
        self.git(clone, "remote", "add", "origin", str(hub))
        self.git(clone, "branch", "side")
        if case == "D":
            self.git(clone, "sparse-checkout", "set", "other")
        self.assertEqual((clone / "toy").exists(), case in "BC")
        for text, then in ("stashed", "stash -q"), ("unpushed", "commit -qam unpushed"), ("staged", "add notes"):
            (clone / "notes").write_text(text)
            self.git(clone, *then.split())
        (clone / "notes").write_text("not staged")
        (clone / "new").write_text("a new file")
        if case == "D":
            return hub, clone, clone
        shutil.copytree(clone, folder, ignore=shutil.ignore_patterns(".git"))
        if case == "C":
            (folder / ".git").symlink_to(clone / ".git")
            (clone / ".git/index.lock").touch()
        else:
            (folder / ".git").write_text("gitdir: %s\n" % (clone / ".git"))
        return hub, clone, folder

    def state(self, clone, folder):
        """Everything a claim has to leave alone, by name."""
        said = self.git(clone, "for-each-ref", "--format=the branch %(refname:short)%09%(objectname:short) %(subject)",
                        "refs/heads") + self.git(clone, "stash", "list", "--format=%gd%x09%h %s") + \
            self.git(clone, "ls-files", "--format=the staged version of %(path)%x09%(objectname)")
        state = dict(line.split("\t", 1) for line in said.splitlines())
        state["the current branch"] = (clone / ".git/HEAD").read_text()
        for path in [*clone.rglob("*"), *folder.rglob("*")]:
            if path.is_file() and ".git" not in path.parts:
                state["the file %s" % path.relative_to(clone.parent)] = path.read_text()
        return state

    def problems(self, case, top):
        hub, clone, folder = self.make(case, top)
        before, main = self.state(clone, folder), self.git(hub, "rev-parse", "main").strip()
        command = [sys.executable, "-m", "warpurse", "claim", "--records", str(folder),
                   *"--project toy --epic e1 --task t1 --agent a".split()]
        try:
            ran = subprocess.run(command, cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=LIMIT)
            code, out, err = ran.returncode, ran.stdout.strip(), ran.stderr
        except subprocess.TimeoutExpired as late:
            code, out, err = "still running after %d seconds" % LIMIT, "", (late.stderr or b"").decode()
        after = self.state(clone, folder)
        # Every file that a new commit on origin added, changed or removed.
        pushed = self.git(hub, "log", "--all", "-m", "--format=", "--name-status", "--not", main).split()
        token = (re.findall(r'^{"claim": "([a-z0-9]+)"}$', out) or ["TOKEN"])[0]
        right = (1, '{"error": "no such task"}', []) if case == "A" else \
            (0, '{"claim": "%s"}' % token, ["A", TASK + "claimed-%s.json" % token])
        found = ["%s was %r and is now %r" % (name, before.get(name), after.get(name))
                 for name in sorted(before | after) if before.get(name) != after.get(name)]
        found += ["the %s should be %s, not %s" % (name, want, got or "nothing") for name, want, got in
                  zip(("exit code", "answer", "push to origin"), right, (code, out, pushed)) if want != got]
        return found and "\n- ".join(["the folder: " + CASES[case], *found]) + "\nGit said:\n" + err[-600:]

    def test_a_claim_leaves_work_in_progress_alone(self):
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.env.update((who + what, "t@t") for who in ("GIT_AUTHOR_", "GIT_COMMITTER_") for what in ("NAME", "EMAIL"))
        for case in CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
                if problems := self.problems(case, pathlib.Path(top).resolve()):
                    self.fail(problems)
