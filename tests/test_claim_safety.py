"""The claim command touches only the clone it's given, whatever the environment and git's settings say."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from tests.test_claim_race import ROOT


class ClaimSafety(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.hub, self.clone, self.other = (pathlib.Path(folder.name, name) for name in ("hub", "clone", "other"))
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", PYTHONPATH=str(ROOT))
        self.env.update((who + what, "t@t") for who in ("GIT_AUTHOR_", "GIT_COMMITTER_") for what in ("NAME", "EMAIL"))
        self.git(".", "init", "-q", "--bare", "-b", "main", self.hub)
        self.git(".", "clone", "-q", self.hub, self.clone)
        self.git(self.clone, "commit", "-q", "--allow-empty", "-m", "nothing yet")
        for project in ("toy", "-x"):
            (self.clone / project / "e1/t1").mkdir(parents=True)
            (self.clone / project / "e1/t1/task.json").write_text("{}")
        self.git(self.clone, "add", "-A")
        self.git(self.clone, "commit", "-q", "-m", "add the tasks")
        self.git(self.clone, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.git(".", "clone", "-q", self.hub, self.other)  # and it gets a commit, an edit and a new file of its own
        self.git(self.other, "commit", "-q", "--allow-empty", "-m", "its own")
        (self.other / "toy/e1/t1/task.json").write_text("an edit")
        (self.other / "new").write_text("a new file")

    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, stdout=subprocess.PIPE).stdout.decode()

    def state(self):
        return [self.git(self.other, *args) for args in (["log", "--all"], ["status", "--porcelain"], ["diff"])]

    def claim(self, code, records, cwd=".", project="toy", **env):
        """Claim, and check the exit code, the pushed files and that the other folder is as it was."""
        before, words = self.state(), ["--epic=e1", "--task=t1", "--agent=a", "--project=" + project]
        ran = subprocess.run([sys.executable, "-m", "warpurse", "claim", "--records", str(records), *words],
                             cwd=cwd, env=dict(self.env, **env), capture_output=True, text=True)
        self.assertEqual(self.state(), before)
        self.assertEqual(ran.returncode, code, ran.stderr)
        if code == 0:
            self.assertRegex(self.git(self.hub, "show", "--format=", "--name-only", "refs/heads/main"),
                             r"\A%s/e1/t1/claimed-\w+\.json\n\Z" % project)

    def hook(self, path, text):
        path.write_text("#!/bin/sh\n" + text)
        path.chmod(0o755)

    def test_no_folder_given(self):
        self.claim(2, "", cwd=self.other)

    def test_a_broken_clone_inside_another(self):
        (self.other / "in/.git").mkdir(parents=True)
        self.claim(1, self.other / "in")

    def test_an_inherited_folder(self):
        self.claim(0, self.clone, GIT_DIR=str(self.other / ".git"), GIT_WORK_TREE=str(self.other))

    def test_the_other_inherited_paths(self):
        git = str(self.other / ".git")
        self.claim(0, self.clone, GIT_INDEX_FILE=git + "/index", GIT_COMMON_DIR=git, GIT_NAMESPACE="n",
                   GIT_OBJECT_DIRECTORY=git + "/objects", GIT_ALTERNATE_OBJECT_DIRECTORIES=git + "/objects")

    def test_a_clone_set_to_another_folder(self):
        self.git(self.clone, "config", "core.worktree", str(self.other))
        self.claim(0, self.clone)

    def test_a_hook_that_adds_a_file(self):
        self.hook(self.clone / ".git/hooks/pre-commit", "echo > extra\ngit add extra\n")
        self.claim(0, self.clone)

    def test_colour_in_a_refused_push(self):
        self.hook(self.hub / "hooks/pre-receive", "[ -e once ] || { touch once; exit 1; }\n")
        for setting in ("color.push", "color.transport"):
            self.git(self.clone, "config", setting, "always")
        self.claim(0, self.clone)

    def test_a_tag_named_main(self):
        self.git(self.clone, "push", "-q", "origin", "HEAD^:refs/tags/main")
        self.claim(0, self.clone)

    def test_a_project_that_starts_with_a_hyphen(self):
        self.claim(0, self.clone, project="-x")
