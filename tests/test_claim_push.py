"""A claim pushes its record and nothing else, whatever the clone's settings say about pushing.

Two of Git's settings change what a push does. With push.recurseSubmodules at "only", Git pushes nothing and still
reports success. With push.followTags on, it pushes the clone's own annotated tags too.

Wrong versions this has to catch:
1. It says it has the task though its record isn't on GitHub, so that a second agent can be told the same.
2. It gives up instead of claiming, with either setting.
3. It pushes a tag.
4. It changes the clone's settings.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

from tests.test_claim_race import ROOT

LIMIT = 30  # seconds. Nothing gets in the way of a push here, so the first try has to do
TASK = "toy/e1/t1/"
SETTINGS = ("push.recurseSubmodules", "only"), ("push.followTags", "true")


class ClaimPush(unittest.TestCase):
    def setUp(self):
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.env.update((who + what, "t@t") for who in ("GIT_AUTHOR_", "GIT_COMMITTER_") for what in ("NAME", "EMAIL"))

    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, text=True,
                              stdout=subprocess.PIPE).stdout.strip()

    def claim(self, clone):
        """Return the exit code and the answer, or what happened instead."""
        command = [sys.executable, "-m", "warpurse", "claim", "--records", str(clone), "--agent", clone.name,
                   *"--project toy --epic e1 --task t1".split()]
        try:
            ran = subprocess.run(command, cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=LIMIT)
        except subprocess.TimeoutExpired:
            return None, "no answer in %d seconds" % LIMIT
        return ran.returncode, ran.stdout.strip()

    def test_a_claim_pushes_its_record_and_nothing_else(self):
        for name, value in SETTINGS:
            with self.subTest(setting="%s is %s" % (name, value)), tempfile.TemporaryDirectory() as folder:
                top = pathlib.Path(folder)
                hub, seed, clones = top / "hub.git", top / "seed", [top / "first", top / "second"]
                self.git(top, "init", "-q", "-b", "main", str(seed))
                (seed / TASK).mkdir(parents=True)
                (seed / TASK / "task.json").write_text("{}\n")
                self.git(seed, "add", "-A")
                self.git(seed, "commit", "-q", "-m", "a free task")
                self.git(top, "clone", "-q", "--bare", str(seed), str(hub))
                before = self.git(hub, "rev-parse", "main")
                for clone in clones:
                    self.git(top, "clone", "-q", str(hub), str(clone))
                    self.git(clone, "tag", "-a", "-m", "a tag of this clone", "mine-" + clone.name)
                    self.git(clone, "config", name, value)
                settings = [(clone / ".git/config").read_text() for clone in clones]

                answers = [self.claim(clone) for clone in clones]

                code, answer = answers[0]
                token = re.fullmatch('{"claim": "([a-z0-9]{12,})"}', answer)
                self.assertTrue(code == 0 and token, "the first agent should get the free task: %s" % (answers[0],))
                record = TASK + "claimed-%s.json" % token[1]
                self.assertEqual(self.git(hub, "log", "--all", "--format=", "--name-status", "--not", before),
                                 "A\t" + record, "GitHub should have the first agent's record and nothing else new")
                self.assertEqual(answers[1], (3, '{"refused": "taken"}'), "the second agent should be refused")
                self.assertEqual(self.git(hub, "for-each-ref", "--format=%(refname)"), "refs/heads/main",
                                 "GitHub should have no new branch or tag")
                self.assertEqual([(clone / ".git/config").read_text() for clone in clones], settings,
                                 "the clones' settings should stay as they were")


if __name__ == "__main__":
    unittest.main()
