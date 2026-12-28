import contextlib
import io
import json
import os
import pathlib
import stat
import tempfile
import unittest
from unittest import mock

from scratch import remove, setup
from tests.fake_github import FakeGitHub

PUBLIC, CLAIMS = "dave/warpurse-scratch", "dave/warpurse-scratch-claims"


class Base(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for patch in (mock.patch.object(tempfile, "tempdir", self.tmp.name),
                      mock.patch.object(setup, "PAUSE", 0)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_script(self, script, *argv, answer="yes"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = script.main(list(argv), gh=self.gh, ask=lambda prompt: answer)
        self.output = out.getvalue()
        return code

    def setup_ok(self):
        self.assertEqual(self.run_script(setup), 0, self.output)


class FirstRun(Base):
    def test_ends_with_the_state_in_the_spec(self):
        self.setup_ok()
        self.assertEqual(set(self.gh.repos), {PUBLIC, CLAIMS})
        public, claims = self.gh.repos[PUBLIC], self.gh.repos[CLAIMS]
        self.assertFalse(public["private"])
        self.assertTrue(claims["private"])
        self.assertLessEqual(
            {".github/workflows/tests.yml", ".github/workflows/proof.yml", "gate.py", "allowed.json",
             "toy/test_start.py"}, set(public["files"]))
        self.assertEqual(json.loads(public["files"]["allowed.json"]),
                         {"accounts": ["dave"], "repo": "randomparity/warpurse",
                          "branch": "claude/project-thread-lvg07t"})

        by_type = {}
        for ruleset in public["rulesets"]:
            self.assertEqual(ruleset["enforcement"], "active")
            self.assertEqual(ruleset["target"], "branch")
            self.assertEqual(ruleset["conditions"], {"ref_name": {"include": ["refs/heads/main"], "exclude": []}})
            for rule in ruleset["rules"]:
                by_type[rule["type"]] = ruleset["bypass_actors"]
        self.assertEqual(set(by_type), {"update", "non_fast_forward", "deletion"})
        self.assertEqual([a["actor_type"] for a in by_type["update"]], ["DeployKey"])
        self.assertEqual(by_type["non_fast_forward"], [])
        self.assertEqual(by_type["deletion"], [])

        proof = public["environments"]["proof"]
        self.assertEqual(proof["deployment_branch_policy"],
                         {"protected_branches": False, "custom_branch_policies": True})
        self.assertEqual([p["name"] for p in proof["policies"]], ["main"])
        self.assertEqual(set(proof["secrets"]), {"BATCH_KEY", "CLAIMS_KEY"})
        for value in proof["secrets"].values():
            self.assertIn("OPENSSH PRIVATE KEY", value)
        self.assertNotEqual(*proof["secrets"].values())
        for repo in (public, claims):
            self.assertEqual([k["read_only"] for k in repo["keys"]], [False])
        self.assertEqual(public["workflow"]["default_workflow_permissions"], "read")
        self.assertEqual(public["actions"]["allowed_actions"], "local_only")
        self.assertFalse(claims["actions"]["enabled"])

    def test_second_run_replaces_the_keys_and_changes_nothing_else(self):
        self.setup_ok()
        before = json.dumps({n: {k: v for k, v in r.items() if k not in ("files", "keys", "environments")}
                             for n, r in self.gh.repos.items()}, sort_keys=True)
        files = dict(self.gh.repos[PUBLIC]["files"])
        secrets = dict(self.gh.repos[PUBLIC]["environments"]["proof"]["secrets"])
        self.setup_ok()
        after = json.dumps({n: {k: v for k, v in r.items() if k not in ("files", "keys", "environments")}
                            for n, r in self.gh.repos.items()}, sort_keys=True)
        self.assertEqual(before, after)
        self.assertEqual(files, self.gh.repos[PUBLIC]["files"])
        proof = self.gh.repos[PUBLIC]["environments"]["proof"]
        self.assertEqual([p["name"] for p in proof["policies"]], ["main"])
        for name, old in secrets.items():
            self.assertNotEqual(old, proof["secrets"][name])
        for repo in self.gh.repos.values():
            self.assertEqual(len(repo["keys"]), 1)

    def test_an_update_to_a_fixed_file_gets_through_the_rule(self):
        self.setup_ok()
        self.gh.repos[PUBLIC]["files"]["gate.py"] = b"old\n"
        self.setup_ok()
        self.assertNotEqual(self.gh.repos[PUBLIC]["files"]["gate.py"], b"old\n")
        self.assertTrue(all(r["enforcement"] == "active" for r in self.gh.repos[PUBLIC]["rulesets"]))

    def test_an_extra_branch_policy_is_removed(self):
        self.setup_ok()
        self.gh.repos[PUBLIC]["environments"]["proof"]["policies"].append({"id": 999, "name": "*"})
        self.setup_ok()
        self.assertEqual([p["name"] for p in self.gh.repos[PUBLIC]["environments"]["proof"]["policies"]], ["main"])


class Refusals(Base):
    def test_a_repo_it_did_not_make_stops_it_before_any_change(self):
        for name in (PUBLIC, CLAIMS):
            with self.subTest(name=name):
                self.gh = FakeGitHub()
                self.gh.add_repo(name, "someone's real work")
                self.assertNotEqual(self.run_script(setup), 0)
                self.assertEqual(self.gh.changes, [])
                self.assertIn(name, self.output)

    def test_a_public_claims_repo_stops_it(self):
        self.gh.add_repo(CLAIMS, setup.MARKER, private=False)
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual(self.gh.changes, [])

    def test_a_foreign_write_key_stops_it_before_any_change(self):
        self.gh.add_repo(PUBLIC, setup.MARKER)
        self.gh.repos[PUBLIC]["keys"].append({"id": 5, "title": "my laptop", "key": "x", "read_only": False})
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual(self.gh.changes, [])
        self.assertIn("my laptop", self.output)

    def test_without_yes_nothing_changes(self):
        for answer in ("", "y", "no", "YES please"):
            self.assertNotEqual(self.run_script(setup, answer=answer), 0)
        self.assertEqual(self.gh.changes, [])

    def test_missing_rights_stop_it_with_the_command_that_fixes_them(self):
        self.gh.scope_list = {"repo"}
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual(self.gh.changes, [])
        self.assertIn("gh auth refresh -h github.com -s workflow", self.output)


class Failures(Base):
    CALLS = [("PUT", "contents/gate.py"), ("PUT", "environments/proof$"), ("POST", "/keys"),
             ("SECRET", "BATCH_KEY"), ("SECRET", "CLAIMS_KEY")]

    def test_a_failed_file_update_leaves_both_rules_on(self):
        self.setup_ok()
        self.gh.repos[PUBLIC]["files"]["gate.py"] = b"old\n"
        self.gh.fail_on = ("PUT", "contents/gate.py")
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual([r["enforcement"] for r in self.gh.repos[PUBLIC]["rulesets"]], ["active", "active"])

    def test_no_private_key_is_left_or_printed(self):
        for call in [None] + self.CALLS:
            with self.subTest(call=call):
                self.gh = FakeGitHub()
                self.gh.fail_on = call
                code = self.run_script(setup)
                self.assertEqual(code == 0, call is None, self.output)
                self.assertEqual(os.listdir(self.tmp.name), [])
                self.assertNotIn("PRIVATE KEY", self.output)

    def test_it_reports_a_state_that_does_not_match(self):
        real = self.gh.api

        def lose_the_rule(method, path, body=None):
            answer = real(method, path, body)
            if method in ("POST", "PUT") and "/rulesets" in path:
                self.gh.repos[PUBLIC]["rulesets"][-1]["enforcement"] = "disabled"
            return answer

        self.gh.api = lose_the_rule
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertIn("doesn't match", self.output)


class Remove(Base):
    def test_deletes_both_after_the_word(self):
        self.setup_ok()
        self.assertEqual(self.run_script(remove, answer="delete"), 0, self.output)
        self.assertEqual(self.gh.repos, {})

    def test_leaves_everything_without_the_word_or_the_marker(self):
        self.setup_ok()
        self.gh.changes.clear()
        self.assertNotEqual(self.run_script(remove, answer="yes"), 0)
        self.gh.repos[CLAIMS]["description"] = "someone's real work"
        self.assertNotEqual(self.run_script(remove, answer="delete"), 0)
        self.assertEqual(self.gh.changes, [])
        self.assertEqual(len(self.gh.repos), 2)

    def test_finishes_a_half_done_removal(self):
        self.setup_ok()
        del self.gh.repos[PUBLIC]
        self.assertEqual(self.run_script(remove, answer="delete"), 0, self.output)
        self.assertEqual(self.gh.repos, {})


class RealGh(unittest.TestCase):
    """The thin layer over the gh command, against a stand-in gh."""

    def stub(self, script):
        folder = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, folder)
        path = pathlib.Path(folder, "gh")
        path.write_text("#!/bin/sh\n" + script)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        self.folder = folder
        return setup.Gh(str(path))

    def test_errors_carry_the_status(self):
        gh = self.stub('echo \'{"message":"Not Found"}\'; echo "gh: Not Found (HTTP 404)" >&2; exit 1\n')
        with self.assertRaises(setup.GhError) as caught:
            gh.api("GET", "repos/a/b")
        self.assertEqual(caught.exception.status, 404)

    def test_a_lost_connection_is_not_a_404(self):
        gh = self.stub('echo "dial tcp: lookup api.github.com: no such host" >&2; exit 1\n')
        with self.assertRaises(setup.GhError) as caught:
            gh.api("GET", "repos/a/b")
        self.assertIsNone(caught.exception.status)

    def test_a_secret_goes_in_on_stdin_only(self):
        gh = self.stub('echo "$@" > "$(dirname "$0")/args"; cat > "$(dirname "$0")/stdin"\n')
        gh.secret("a/b", "proof", "BATCH_KEY", "s3cret\n")
        self.assertNotIn("s3cret", pathlib.Path(self.folder, "args").read_text())
        self.assertEqual(pathlib.Path(self.folder, "stdin").read_text(), "s3cret\n")

    def test_scopes_come_from_the_header(self):
        gh = self.stub("printf 'HTTP/2.0 200 OK\\r\\nX-Oauth-Scopes: gist, repo, workflow\\r\\n\\r\\n{}'\n")
        self.assertEqual(gh.scopes(), {"gist", "repo", "workflow"})
        gh = self.stub("printf 'HTTP/2.0 200 OK\\r\\n\\r\\n{}'\n")
        self.assertIsNone(gh.scopes())


if __name__ == "__main__":
    unittest.main()
