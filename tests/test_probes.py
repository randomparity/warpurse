"""A refusal counts only when GitHub's rule gave it and main stayed put."""

import unittest
from unittest import mock

from proof import outside, probes
from proof.outside import refused_by_github
from proof.probes import refused_by_rule

RULE = ("remote: error: GH013: Repository rule violations found for refs/heads/main.\n"
        "remote: - Cannot update this protected ref.\n ! [remote rejected] x -> main (push declined)\n")


class RefusedByRule(unittest.TestCase):
    def test_a_rule_refusal(self):
        self.assertTrue(refused_by_rule(1, RULE, "a", "a", "Cannot update"))

    def test_anything_else_is_not_a_refusal(self):
        cases = {
            "it went through": (0, "", "a", "b"),
            "it said no but main moved": (1, RULE, "a", "b"),
            "a lost connection": (128, "ssh: connect to host github.com port 22: timed out", "a", "a"),
            "a wrong key": (128, "git@github.com: Permission denied (publickey).", "a", "a"),
            "only out of date": (1, " ! [rejected] x -> main (non-fast-forward)", "a", "a"),
            "another rule": (1, RULE.replace("Cannot update", "Cannot delete"), "a", "a"),
            "words without a rule": (1, RULE.replace("GH013", "GH000"), "a", "a"),
            "main can't be read": (1, RULE, "", ""),
        }
        for name, (code, text, before, after) in cases.items():
            with self.subTest(name):
                self.assertFalse(refused_by_rule(code, text, before, after, "Cannot update"))


class RefusedByGitHub(unittest.TestCase):
    def test_only_githubs_own_words_count(self):
        self.assertTrue(refused_by_github("gh: Resource not accessible by integration (HTTP 403)"))
        self.assertTrue(refused_by_github("gh: Not Found (HTTP 404)"))
        self.assertFalse(refused_by_github("gh: Access to this GitHub API path is not permitted "
                                           "through this proxy. (HTTP 403)"))
        self.assertFalse(refused_by_github("dial tcp: no such host"))
        self.assertFalse(refused_by_github(""))

    def test_the_claims_repo_counts_as_shut_only_on_githubs_word(self):
        for answer, shut in (((None, "gh: Not Found (HTTP 404)"), True),
                             ((None, "dial tcp: no such host"), False),
                             ((None, "gh: API rate limit exceeded (HTTP 403)"), False),
                             ((None, "GitHub access to this repository is not enabled for this session. (HTTP 403)"), False),
                             (({"full_name": "x/y-claims"}, ""), False)):
            with self.subTest(answer), mock.patch.object(outside, "gh", return_value=answer), \
                    mock.patch("builtins.print"):
                self.assertEqual(outside.claims_are_shut("x/y"), shut)


class EveryProbe(unittest.TestCase):
    def setUp(self):
        self.probes = probes.Probes.__new__(probes.Probes)
        self.probes.results, self.said = [], []
        say = mock.patch.object(probes, "say", side_effect=self.said.append)
        say.start()
        self.addCleanup(say.stop)

    def test_a_broken_probe_is_a_fail_and_the_rest_still_run(self):
        names = ["land_a_change", "builder_pushes_main", "batch_key_forces_main", "builder_edits_rules",
                 "another_branch_wants_the_key", "gate_refuses_a_stranger", "claims_stay_private"]
        for broken in names:
            ran = []
            self.probes.results = []

            def probe(name, broken=broken, ran=ran):
                ran.append(name)
                if name == broken:
                    raise RuntimeError("it broke")
                self.probes.result(name, True, "")

            with self.subTest(broken), mock.patch.multiple(
                    self.probes, **{name: lambda name=name: probe(name) for name in names}):
                self.assertFalse(self.probes.all())
                self.assertEqual(ran, names)
                self.assertEqual(self.probes.results.count(False), 1)
                self.assertTrue([text for text in self.said if text.startswith("FAIL") and "it broke" in text])

    def test_a_job_that_never_started_can_have_no_steps(self):
        self.probes.repo, self.probes.token, self.probes.run_id, self.probes.batch = "x/y", "t", "1", mock.Mock()
        jobs = [{"name": "plain", "conclusion": "success", "steps": [{"name": "Ask without the environment"}]},
                {"name": "environment", "conclusion": "failure", "steps": None}]
        with mock.patch.object(probes, "wait_for", return_value={"id": 1, "html_url": "u"}), \
                mock.patch.object(probes, "api", return_value=(200, {"jobs": jobs})):
            self.probes.another_branch_wants_the_key()
        self.assertEqual(self.probes.results, [True])


if __name__ == "__main__":
    unittest.main()
