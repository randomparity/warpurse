import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

GATE = pathlib.Path(__file__).parent.parent / "scratch" / "files" / "gate.py"


def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True,
                          text=True).stdout.strip()


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = pathlib.Path(tmp.name)
        repo = cls.root / "warpurse"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")
        git(repo, "commit", "-q", "--allow-empty", "-m", "base")
        git(repo, "checkout", "-q", "-b", "epic")
        git(repo, "commit", "-q", "--allow-empty", "-m", "on the epic")
        cls.good = git(repo, "rev-parse", "HEAD")
        git(repo, "checkout", "-q", "-b", "other", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "elsewhere")
        cls.other = git(repo, "rev-parse", "HEAD")
        cls.repo = repo

    def gate(self, actor, body):
        work = pathlib.Path(tempfile.mkdtemp(dir=self.root))
        (work / "allowed.json").write_text(json.dumps(
            {"accounts": ["Dave"], "repo": "x/warpurse", "branch": "epic"}))
        (work / "gate.py").write_text(GATE.read_text())
        output = work / "output"
        env = dict(os.environ, ACTOR=actor, BODY=body, GITHUB_OUTPUT=str(output),
                   GATE_URL=str(self.repo))
        done = subprocess.run([sys.executable, "gate.py"], cwd=work, env=env, capture_output=True, text=True)
        written = output.read_text() if output.exists() else ""
        return done, dict(line.split("=", 1) for line in written.splitlines())

    def test_a_listed_account_and_a_commit_on_the_branch_pass(self):
        for actor in ("Dave", "dave"):
            done, out = self.gate(actor, "/prove %s probes\r\n" % self.good)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(out, {"go": "true", "sha": self.good, "mode": "probes"})

    def test_everything_else_is_refused(self):
        sha = self.good
        cases = {
            "another account": ("mallory", "/prove %s probes" % sha),
            "a similar account": ("dave2", "/prove %s probes" % sha),
            "no account": ("", "/prove %s probes" % sha),
            "a commit on another branch": ("dave", "/prove %s probes" % self.other),
            "an unknown commit": ("dave", "/prove %s probes" % ("0" * 40)),
            "a branch name": ("dave", "/prove epic probes"),
            "a short commit": ("dave", "/prove %s probes" % sha[:12]),
            "no mode": ("dave", "/prove %s" % sha),
            "extra words": ("dave", "/prove %s probes now" % sha),
            "a second line": ("dave", "/prove %s probes\ngo=true" % sha),
            "a shell trick": ("dave", "/prove %s $(id)" % sha),
            "an option": ("dave", "/prove --upload-pack=x%s probes" % sha),
        }
        for name, (actor, body) in cases.items():
            with self.subTest(name):
                done, out = self.gate(actor, body)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(out, {"go": "false"})
                self.assertIn("refused", done.stdout)

    def test_a_repo_it_cannot_read_is_an_error_and_never_a_go(self):
        old, self.repo = self.repo, self.root / "missing"
        try:
            done, out = self.gate("dave", "/prove %s probes" % self.good)
        finally:
            self.repo = old
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("true", out.values())


if __name__ == "__main__":
    unittest.main()
