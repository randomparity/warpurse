"""A refusal counts only when GitHub's rule gave it and main stayed put."""

import unittest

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


if __name__ == "__main__":
    unittest.main()
