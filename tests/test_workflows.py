import pathlib
import re
import shutil
import subprocess
import unittest

FOLDER = pathlib.Path(__file__).parent.parent / "scratch" / "files" / ".github" / "workflows"


class Workflows(unittest.TestCase):
    def setUp(self):
        self.files = {p.name: p.read_text() for p in FOLDER.glob("*.yml")}
        self.assertEqual(set(self.files), {"tests.yml", "proof.yml"})

    def test_no_third_party_actions(self):
        for name, text in self.files.items():
            self.assertNotRegex(text, r"(?m)^\s*-?\s*uses:", name)

    def test_no_expression_inside_a_command(self):
        for name, text in self.files.items():
            for block in re.findall(r"(?ms)^(\s*)(?:- )?run: \|\n(.*?)(?=^\s*- |\Z|^  \w)", text):
                self.assertNotIn("${{", block[1], name)
            self.assertNotRegex(text, r"(?m)run: [^|\n]*\$\{\{", name)

    def test_only_the_guarded_job_sees_the_keys(self):
        proof = self.files["proof.yml"]
        gate, rest = proof.split("\n  machine:\n")
        self.assertNotIn("secrets.", gate)
        self.assertNotIn("environment:", gate)
        self.assertIn("environment: proof", rest)
        self.assertIn("needs: gate", rest)
        self.assertIn("if: needs.gate.outputs.go == 'true'", rest)
        self.assertNotIn("secrets.", self.files["tests.yml"])

    @unittest.skipUnless(shutil.which("actionlint"), "actionlint isn't installed")
    def test_actionlint(self):
        done = subprocess.run(["actionlint", *map(str, FOLDER.glob("*.yml"))], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
