"""The race program from start to end on local repos, with a made-up command that knows who has to win."""

import contextlib
import io
import pathlib
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from proof import checks, count, run
from tests.local_github import LocalGitHub

KEY = "-----BEGIN KEY-----\nc2VjcmV0c2VjcmV0\n-----END KEY-----\n"
# machine-1 wins, and the others only say what a loser would.
COMMAND = """
import json, os, pathlib, subprocess, sys
args = dict(zip(sys.argv[2::2], sys.argv[3::2]))
print("! [rejected] HEAD -> main (fetch first)", [os.environ.get(n) for n in ("CLAIMS_KEY", "GITHUB_TOKEN")],
      "https://me:word@github.com/", file=sys.stderr)
if args["--agent"] != "machine-1":
    print(json.dumps({"refused": "taken"}))
    sys.exit(3)
name = "/".join([args["--project"], args["--epic"], args["--task"], "claimed-abcdefabcdef.json"])
def git(*step):
    subprocess.run(["git", "-C", args["--records"], *step], check=True)
git("reset", "-q", "--hard", "origin/main")
pathlib.Path(args["--records"], name).write_text(json.dumps({"agent": args["--agent"]}))
git("add", "-A")
git("commit", "-q", "-m", "claim")
git("push", "-q", "origin", "HEAD:main")
print(json.dumps({"claim": "abcdefabcdef"}))
"""


class Program(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder, self.printed = pathlib.Path(tmp.name), io.StringIO()
        redirect = contextlib.redirect_stdout(self.printed)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def patch(self, *patches):
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def go(self, text=None):
        """All thirteen machines. Returns their results and the last block."""
        self.install(text)
        self.patch(*LocalGitHub(self.folder).patches(CLAIMS_KEY=KEY))
        with ThreadPoolExecutor(13) as pool:
            results = list(pool.map(lambda n: checks.main(n, "check-1"), range(13)))
        self.assertEqual(results[1:], [True] * 12)
        return results[0], self.printed.getvalue().split("=== result ===\n")[1]

    def install(self, text):
        root = self.folder / "under-test"
        root.mkdir()
        if text is not None:
            (root / "warpurse").mkdir()
            (root / "warpurse" / "__main__.py").write_text(text)
        self.patch(mock.patch.object(checks, "ROOT", root))

    def test_a_pass_with_its_evidence_and_without_secrets(self):
        self.assertEqual(self.go(COMMAND), (True, "PASS\n"), self.printed.getvalue())
        text = self.printed.getvalue()
        for shown in (r"machine-8: started the command at \S+Z \(\d+\.\d+\), 0\.\d+ seconds after the shared start",
                      r"\nA\tr5-1-c1/e1/t1/claimed-abcdefabcdef\.json", r"version under test: \w{40}\n",
                      r'\nr5-1-c1/e1/t10/claimed-0123456789ab.json \{"at"', r"\n\w{40} \w{40} \S+ claim\n"):
            self.assertRegex(text, shown)
        self.assertIn("[None, None] https://github.com/", text)
        self.assertNotRegex(text, "c2Vj|the-token|me:word")

    def test_a_missing_command(self):
        self.assertEqual(self.go(), (False, "MISSING\n    there's no claim command\n"))

    def test_a_wrong_command(self):
        passed, result = self.go(COMMAND.replace("abcdefabcdef.json", "another00000.json"))
        self.assertFalse(passed)
        self.assertRegex(result, r"^FAIL\n    machine-1 was told it has the task, but \S+ isn't there\n")

    def test_the_last_block(self):
        for fails, excuses, word in ((["a"], [], "FAIL"), ([], ["a"], "DOESN'T COUNT"), ([], [], "PASS")):
            self.assertEqual(checks.verdict([], fails, excuses), word == "PASS")
            block = word + ("\n" if word == "PASS" else "\n    a\n")
            self.assertEqual(self.printed.getvalue().split("=== result ===\n")[-1], block)

    def test_a_hanging_command_is_stopped_with_its_children(self):
        self.install("import subprocess\nsubprocess.run(['sleep', '60'])")
        began = time.time()
        with mock.patch.object(count, "LIMIT", 1):
            row = checks.command("machine-1", self.folder, "p/e/t")
        self.assertLess(time.time() - began, 20)
        self.assertEqual(row["problem"], "it was still running after 1 seconds")

    def test_the_waits_keep_the_machines_notes_away_from_the_claims(self):
        self.assertGreaterEqual(checks.LEAD, 45)
        self.assertGreaterEqual(checks.QUIET, 45)

    def test_a_late_machine_says_so_and_doesnt_claim(self):
        self.patch(*LocalGitHub(self.folder).patches())
        m = checks.Machine(self.folder / "m", 4)
        m.post("start/race", {"at": time.time() - 3, "task": "p/e/t"})
        checks.race(m)
        row = m.posted("answer")["machine-4"]
        self.assertRegex(row["problem"], r"it came 3\.\d seconds late")
        self.assertIsNone(row["started"])
        self.assertNotIn("$ warpurse", self.printed.getvalue())

    def test_a_crash_is_printed_without_the_token(self):
        env = {"MACHINE": "0", "MODE": "check-1", "GITHUB_TOKEN": "tok_123"}
        with mock.patch.dict("os.environ", env), \
                mock.patch.object(checks, "Machine", side_effect=RuntimeError("https://x:tok_123@github.com")):
            self.assertEqual(run.main(), 1)
        self.assertIn("RuntimeError", self.printed.getvalue())
        self.assertIn("FAIL\n    the race couldn't be finished", self.printed.getvalue())
        self.assertNotIn("tok_123", self.printed.getvalue())


if __name__ == "__main__":
    unittest.main()
