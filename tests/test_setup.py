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
             "toy/test_start.py", "toy/test_numbers.py"}, set(public["files"]))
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
        self.assertFalse(self.gh.history_rule_off)

    def test_only_the_named_files_are_put_there(self):
        self.setup_ok()
        self.assertEqual(set(self.gh.repos[PUBLIC]["files"]), {
            "README.md", ".github/workflows/tests.yml", ".github/workflows/proof.yml", "gate.py",
            "allowed.json", "toy/test_start.py", "toy/test_numbers.py"})

    def test_a_default_branch_with_another_name_is_renamed_also_after_a_half_done_run(self):
        self.gh.default_branch = "master"
        self.gh.fail_on = ("POST", "rename")
        self.assertNotEqual(self.run_script(setup), 0)
        self.gh.fail_on = None
        self.setup_ok()
        self.assertEqual({r["default_branch"] for r in self.gh.repos.values()}, {"main"})

    def test_it_says_what_the_owner_has_to_know(self):
        with mock.patch.dict(os.environ, {"GH_TOKEN": "x"}):
            self.setup_ok()
        for words in ("Only select repositories", "don't revoke", "GH_TOKEN"):
            self.assertIn(words, self.output)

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

    def test_a_renamed_repo_is_left_alone_by_both_scripts(self):
        self.setup_ok()
        self.gh.repos["dave/real-work"] = self.gh.repos.pop(PUBLIC)
        self.gh.moved[PUBLIC] = "dave/real-work"
        self.gh.changes.clear()
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertNotEqual(self.run_script(remove, answer="delete"), 0)
        self.assertEqual(self.gh.changes, [])

    def test_an_error_other_than_not_found_is_not_taken_for_a_free_name(self):
        self.gh.fail_on = ("GET", "repos/dave/warpurse-scratch$")
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual(self.gh.changes, [])

    def test_a_missing_ssh_keygen_stops_it_before_any_change(self):
        with mock.patch.object(setup.shutil, "which", return_value=None):
            self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual(self.gh.changes, [])
        self.assertIn("ssh-keygen", self.output)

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

    def test_a_short_outage_does_not_leave_the_rule_off(self):
        self.setup_ok()
        self.gh.repos[PUBLIC]["files"]["gate.py"] = b"old\n"
        real, failures = self.gh.api, []

        def outage(method, path, body=None):
            if path.endswith("contents/gate.py") and method == "PUT" or 0 < len(failures) < 4:
                failures.append(path)
                raise setup.GhError(None, "no route to host")
            return real(method, path, body)

        self.gh.api = outage
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertEqual([r["enforcement"] for r in self.gh.repos[PUBLIC]["rulesets"]], ["active", "active"])

    def test_a_long_outage_is_reported_as_an_open_main(self):
        self.setup_ok()
        self.gh.repos[PUBLIC]["files"]["gate.py"] = b"old\n"
        real, down = self.gh.api, []

        def outage(method, path, body=None):
            if down or path.endswith("contents/gate.py") and method == "PUT":
                down.append(path)
                raise setup.GhError(None, "no route to host")
            return real(method, path, body)

        self.gh.api = outage
        self.assertNotEqual(self.run_script(setup), 0)
        self.assertIn("isn't protected", self.output)

    def test_each_part_of_the_state_is_read_back(self):
        def spoil(change):
            self.gh = FakeGitHub()
            real = self.gh.secret

            def last_step(repo, env, name, value):
                real(repo, env, name, value)
                if name == "CLAIMS_KEY":
                    self.gh.fail_on = None
                    self.spoiled = change
            self.gh.secret = last_step
            real_api = self.gh.api

            def api(method, path, body=None):
                if self.spoiled and method == "GET":
                    self.spoiled(self.gh.repos[PUBLIC], self.gh.repos[CLAIMS])
                return real_api(method, path, body)
            self.gh.api = api

        def proof(public):
            return public["environments"]["proof"]

        changes = {
            "visibility": lambda p, c: c.update(private=False),
            "main branch": lambda p, c: p.update(default_branch="master"),
            "write keys": lambda p, c: p.update(keys=p["keys"][:1] * 2),
            "gate.py": lambda p, c: p["files"].update({"gate.py": b"other"}),
            "stored keys": lambda p, c: proof(p)["secrets"].pop("BATCH_KEY", None),
            "which branches": lambda p, c: proof(p).update(policies=[{"id": 1, "name": "main"}, {"id": 2, "name": "*"}]),
            "workflow's token": lambda p, c: p["workflow"].update(can_approve_pull_request_reviews=False),
            "deploy keys move main": lambda p, c: p["rulesets"][0].update(
                bypass_actors=[{"actor_type": "RepositoryRole"}]),
        }
        for words, change in changes.items():
            with self.subTest(words):
                self.spoiled = None
                spoil(change)
                self.assertNotEqual(self.run_script(setup), 0)
                self.assertIn(words, self.output)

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

    def test_missing_rights_stop_it(self):
        self.setup_ok()
        self.gh.scope_list = {"repo", "workflow"}
        self.assertNotEqual(self.run_script(remove, answer="delete"), 0)
        self.assertEqual(len(self.gh.repos), 2)
        self.assertIn("-s delete_repo", self.output)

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
        self.assertEqual(pathlib.Path(self.folder, "args").read_text().split(),
                         ["secret", "set", "BATCH_KEY", "--repo", "a/b", "--env", "proof"])
        self.assertEqual(pathlib.Path(self.folder, "stdin").read_text(), "s3cret\n")

    def test_a_failed_secret_is_not_repeated_in_the_error(self):
        gh = self.stub("cat > /dev/null; echo broken >&2; exit 1\n")
        with self.assertRaises(setup.GhError) as caught:
            gh.secret("a/b", "proof", "BATCH_KEY", "s3cret\n")
        self.assertNotIn("s3cret", str(caught.exception))

    def test_it_only_ever_talks_to_github_com(self):
        gh = self.stub('printf \'"%s"\' "$GH_HOST"\n')
        with mock.patch.dict(os.environ, {"GH_HOST": "ghe.example.invalid"}):
            self.assertEqual(gh.api("GET", "user"), "github.com")

    def test_scopes_come_from_the_header(self):
        gh = self.stub("printf 'HTTP/2.0 200 OK\\r\\nX-Oauth-Scopes: gist, repo, workflow\\r\\n\\r\\n{}'\n")
        self.assertEqual(gh.scopes(), {"gist", "repo", "workflow"})
        gh = self.stub("printf 'HTTP/2.0 200 OK\\r\\n\\r\\n{}'\n")
        self.assertIsNone(gh.scopes())


if __name__ == "__main__":
    unittest.main()
