"""A refusal counts only when GitHub's rule gave it and main stayed put."""

import unittest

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
            "main can't be read": (1, RULE, "", ""),
        }
        for name, (code, text, before, after) in cases.items():
            with self.subTest(name):
                self.assertFalse(refused_by_rule(code, text, before, after, "Cannot update"))


if __name__ == "__main__":
    unittest.main()
