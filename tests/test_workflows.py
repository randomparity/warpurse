import pathlib
import re
import shutil
import subprocess
import unittest

FOLDER = pathlib.Path(__file__).parent.parent / "scratch" / "files" / ".github" / "workflows"


WANTED = {
    "proof.yml": r"""
outputs:
go: ${{ steps.gate.outputs.go }}
sha: ${{ steps.gate.outputs.sha }}
mode: ${{ steps.gate.outputs.mode }}
run: |
git init -q .
git fetch -q --depth 1 "https://github.com/$GITHUB_REPOSITORY" "$GITHUB_SHA"
git checkout -q FETCH_HEAD
env:
ACTOR: ${{ github.event.comment.user.login }}
BODY: ${{ github.event.comment.body }}
run: python3 gate.py
env:
SHA: ${{ needs.gate.outputs.sha }}
run: |
git init -q warpurse
cd warpurse
git fetch -q --depth 1 https://github.com/randomparity/warpurse "$SHA"
git checkout -q FETCH_HEAD
echo "version under test: $(git rev-parse HEAD)"
env:
MACHINE: ${{ matrix.machine }}
MODE: ${{ needs.gate.outputs.mode }}
BATCH_KEY: ${{ secrets.BATCH_KEY }}
CLAIMS_KEY: ${{ secrets.CLAIMS_KEY }}
GITHUB_TOKEN: ${{ github.token }}
run: python3 -m proof.run
""",
    "tests.yml": r"""
outputs:
files: ${{ steps.list.outputs.files }}
run: |
git init -q .
git fetch -q --depth 1 "https://github.com/$GITHUB_REPOSITORY" "$GITHUB_SHA"
git checkout -q FETCH_HEAD
run: |
python3 - <<'PY' >> "$GITHUB_OUTPUT"
import json, pathlib, re, sys
names = sorted(p.name for p in pathlib.Path("toy").glob("test_*.py"))
if not names or not all(re.fullmatch(r"test_[a-z0-9_]+\.py", n) for n in names):
sys.exit("no tests, or a test with an odd name")
print("files=" + json.dumps(names))
PY
run: |
git init -q .
git fetch -q --depth 1 "https://github.com/$GITHUB_REPOSITORY" "$GITHUB_SHA"
git checkout -q FETCH_HEAD
env:
FILE: ${{ matrix.file }}
run: python3 -m unittest -v "toy/$FILE"
env:
LISTED: ${{ needs.list.result }}
TESTED: ${{ needs.test.result }}
run: test "$LISTED" = success && test "$TESTED" = success
""",
}


def blocks(text):
    """Every env, outputs and run line of a workflow, with what's inside them."""
    kept, depth = [], None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if depth is not None and indent <= depth:
            depth = None
        if re.match(r"\s*(- )?(env|outputs|run):", line):
            depth = indent
        if depth is not None:
            kept.append(line.strip())
    return kept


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

    def test_the_fixed_parts_later_tasks_rely_on(self):
        """A wrong line here would cost the owner a second setup run."""
        proof, tests = self.files["proof.yml"], self.files["tests.yml"]
        self.assertIn("\non:\n  issue_comment:\n    types: [created]\npermissions: {}\n", proof)
        self.assertIn("machine: [%s]\n" % ", ".join(map(str, range(13))), proof)
        self.assertIn("    permissions:\n      actions: write\n      contents: write\n      issues: write\n"
                      "      pull-requests: write\n", proof)
        self.assertIn('\non:\n  push:\n    branches: ["batch/**"]\npermissions:\n  contents: read\njobs:\n', tests)
        self.assertIn("    if: always()\n    needs: [list, test]\n", tests)

    def test_every_env_outputs_and_run_line(self):
        self.maxDiff = None
        for name, wanted in WANTED.items():
            self.assertEqual(blocks(self.files[name]), wanted.strip("\n").splitlines(), name)

    @unittest.skipUnless(shutil.which("actionlint"), "actionlint isn't installed")
    def test_actionlint(self):
        done = subprocess.run(["actionlint", *map(str, FOLDER.glob("*.yml"))], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
