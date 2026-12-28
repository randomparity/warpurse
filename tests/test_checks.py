"""The proof program itself: its commands, its races, its last block, and a whole run on local repos."""

import contextlib
import io
import pathlib
import re
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from proof import checks, github, run
from proof.decide import DECIDE, answer, missing
from tests.local_github import LocalGitHub

KEY = "-----BEGIN KEY-----\nc2VjcmV0c2VjcmV0\nZm9v\n-----END KEY-----\n"


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name)
        self.printed = io.StringIO()
        redirect = contextlib.redirect_stdout(self.printed)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def start(self, **secrets):
        self.hub = LocalGitHub(self.folder)
        for patch in self.hub.patches(**secrets):
            patch.start()
            self.addCleanup(patch.stop)

    def install_command(self, text):
        """Put a warpurse package with this program in place of the version under test."""
        package = self.folder / "under-test" / "warpurse"
        package.mkdir(parents=True)
        (package / "__main__.py").write_text(text)
        patch = mock.patch.object(checks, "ROOT", package.parent)
        patch.start()
        self.addCleanup(patch.stop)

    def machines(self, mode):
        with ThreadPoolExecutor(13) as pool:
            return list(pool.map(lambda n: checks.main(n, mode), range(13)))


class Commands(Local):
    def test_a_missing_command(self):
        with mock.patch.object(checks, "ROOT", self.folder):
            self.assertTrue(missing(checks.command("claim")))
            with self.assertRaises(checks.Missing):
                checks.ask("claim")
        self.install_command("import argparse\np = argparse.ArgumentParser()\n"
                             "p.add_argument('command', choices=['claim'])\np.parse_args()\nprint('{}')")
        self.assertFalse(missing(checks.command("claim")))
        self.assertTrue(missing(checks.command("batch")))

    def test_a_command_that_breaks_is_not_missing_and_not_an_answer(self):
        cases = {"a crash": "raise SystemExit('no')", "a broken import": "import warpurse.steps",
                 "another output": "print('done')", "no output": "", "not an object": "print(5)",
                 "a refusal without its exit code": "print('{\"refused\": \"taken\"}')",
                 "a claim with a refusal's exit code": "print('{\"claim\": \"a\"}'); raise SystemExit(3)",
                 "a death": "import os; os.kill(os.getpid(), 9)"}
        self.install_command("")
        for name, text in cases.items():
            with self.subTest(name):
                (checks.ROOT / "warpurse" / "__main__.py").write_text(text)
                row = checks.command("claim")
                self.assertFalse(missing(row))
                self.assertEqual(answer(row)[0], "broken")

    def test_a_hanging_command_is_stopped_with_its_children(self):
        self.install_command("import subprocess\nsubprocess.run(['sleep', '60'])")
        began = time.time()
        row = checks.command("claim", limit=1)
        self.assertLess(time.time() - began, 20)
        self.assertIn("hung", answer(row)[1])

    def test_a_command_gets_the_token_and_the_stage_only_when_it_should_and_never_a_key(self):
        self.install_command("import os; print({k: os.environ.get(k) for k in "
                             "('BATCH_KEY', 'CLAIMS_KEY', 'GITHUB_TOKEN', 'WARPURSE_KILL_AT')})")
        with mock.patch.dict("os.environ", BATCH_KEY="k", CLAIMS_KEY="k", GITHUB_TOKEN="tok"):
            self.assertEqual(set(eval(checks.command("claim")["out"]).values()), {None})
            row = checks.command("batch", token="ghs", stage="after-main")
        self.assertEqual(eval(row["out"]), {"BATCH_KEY": None, "CLAIMS_KEY": None, "GITHUB_TOKEN": "ghs",
                                            "WARPURSE_KILL_AT": "after-main"})

    def test_nothing_secret_is_printed_or_kept(self):
        self.install_command("import sys\nfor out in (sys.stdout, sys.stderr): print(%r, file=out)"
                             % (KEY + "tok_123 https://x-access-token:other@github.com/a/b"))
        with mock.patch.dict("os.environ", BATCH_KEY=KEY, CLAIMS_KEY=KEY, GITHUB_TOKEN="tok_123"):
            row = checks.command("claim", "https://me:word@github.com/")
            github.say("fatal: unable to access 'https://x-access-token:tok_123@github.com/a/b/'")
        for text in (row["out"], row["err"], self.printed.getvalue()):
            self.assertIn("https://github.com/", text)
            self.assertNotRegex(text, "tok_123|c2Vj|Zm9v|other@|me:word")

    def test_a_crash_is_printed_without_the_token(self):
        env = {"MACHINE": "0", "MODE": "checks", "GITHUB_TOKEN": "tok_123"}
        errors = io.StringIO()
        with mock.patch.dict("os.environ", env), contextlib.redirect_stderr(errors), \
                mock.patch.object(checks, "main", side_effect=RuntimeError("https://x:tok_123@github.com")):
            self.assertEqual(run.main(), 1)
        self.assertIn("RuntimeError", self.printed.getvalue())
        self.assertNotIn("tok_123", self.printed.getvalue() + errors.getvalue())


class Races(Local):
    def test_the_start_is_far_enough_ahead_and_answers_come_long_enough_after_it(self):
        self.assertGreaterEqual(checks.start_time() - time.time(), 45)
        self.assertGreaterEqual(checks.QUIET, 45)

    def test_a_late_machine_says_so_doesnt_claim_and_fails_the_race(self):
        self.start()
        m = checks.Machine(self.folder / "m", 4, "check-1")
        m.post("1", "start", {"at": time.time() - 3, "project": "p", "tasks": {"4": "e1/t1"}})
        checks.run_race(m, m.claims_clone(), "1")
        row = m.posted("1")["4.json"]
        self.assertRegex(row["problem"], r"machine 4 came 3\.\d seconds late")
        self.assertIn("machine 4 came", self.printed.getvalue())
        self.assertNotIn("$ warpurse", self.printed.getvalue())
        self.assertTrue([p for p in DECIDE[1]({"rows": {"4": row}, "records": {}}) if "late" in p])


class LastBlock(Local):
    def test_only_a_pass_for_every_check_that_was_to_run_is_a_success(self):
        good = ("PASS", [])
        self.assertTrue(checks.summary([1, 2], {1: good, 2: good}))
        for name, verdicts in {"failed": {1: good, 2: ("FAIL", ["why"])}, "missing": {1: good, 2: ("MISSING", [])},
                               "never reported": {1: good}}.items():
            with self.subTest(name):
                self.assertFalse(checks.summary([1, 2], verdicts))
        self.assertIn("check 2: FAIL\n    it never reported", self.printed.getvalue())

    def test_a_crashing_check_is_a_fail_with_its_reason(self):
        for error, word in ((RuntimeError("why"), "FAIL"), (checks.Missing("claim"), "MISSING")):
            with mock.patch.dict(checks.CHECKS, {4: mock.Mock(side_effect=error)}):
                self.assertEqual(checks.judge(None, 4)[0], word)


class WholeRun(Local):
    def test_with_nothing_built_every_check_is_missing(self):
        self.start()
        with mock.patch.object(checks, "ROOT", self.folder):  # stays true once the commands exist
            self.assertEqual(self.machines("checks"), [False] + [True] * 12)
        text = self.printed.getvalue()  # long, so it's kept out of the failure messages
        block = text.split("=== result ===\n")[1]
        self.assertEqual(re.findall(r"check (\d): (\w+)", block), [(str(n), "MISSING") for n in range(1, 9)])
        self.assertEqual(text.count("No module named warpurse"), 8 + 4 * 12 + 6)
        for shown in (r"A\tr5-1-c2-epic-usd/e1/epic\.json", "version under test: " + self.hub.version,
                      r'r5-1-c1/limits\.json \{"usd": 1000, "minutes": 1000, "silent_seconds": 3600\}',
                      r"every move of main.*\n\S+Z \w{40} -> \w{40}\n  no tests ran on it"):
            self.assertTrue(re.search(shown, text), "not printed: " + shown)

    def test_a_mode_leaves_the_machines_it_doesnt_need_alone(self):
        self.start()
        with mock.patch.object(checks, "ROOT", self.folder), \
                mock.patch.object(checks, "Machine", side_effect=AssertionError("not needed")):
            for mode, idle in (("check-1", range(9, 13)), ("check-3", range(1, 12)), ("check-8", range(1, 13))):
                self.assertTrue(all(checks.main(n, mode) for n in idle))
        self.assertEqual(checks.SILENT["checks-60min"], 3600)

    def test_what_github_says_about_main_and_the_tests(self):
        self.start()
        leader = checks.Leader(self.folder / "m", 0, "check-5")
        bench = checks.Bench(leader, "5", ["a"])
        bench.move_main(bench.other("other", "8\n"))
        other = leader.builder.main()
        evidence = bench.evidence(other=other)
        self.assertEqual([(m["before"], m["after"]) for m in evidence["moves"]], [(bench.start, other)])
        self.assertEqual([(r["commit"], r["conclusion"]) for r in evidence["runs"]], [(other, "success")])
        self.assertEqual((evidence["main"], evidence["in_main"]), (other, [other]))


if __name__ == "__main__":
    unittest.main()
