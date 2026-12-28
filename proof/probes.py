"""Task 1's probes that run inside a proof run. The spec is specs/epic-1/task-1.md.

Probe 7, and a second look at 4, need a builder's own session. See proof/outside.py.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import time
import traceback

from proof.github import Clone, api, say

THIEF = """name: thief
on:
  push:
    branches: ["thief/**"]
permissions: {}
jobs:
  plain:
    runs-on: ubuntu-24.04
    steps:
      - name: Ask without the environment
        env:
          KEY: ${{ secrets.BATCH_KEY }}
        run: if [ -z "$KEY" ]; then echo "no key here"; else echo "GOT THE KEY"; exit 1; fi
  environment:
    runs-on: ubuntu-24.04
    environment: proof
    steps:
      - name: Ask with the environment
        env:
          KEY: ${{ secrets.BATCH_KEY }}
        run: if [ -z "$KEY" ]; then echo "no key here"; else echo "GOT THE KEY"; fi
"""


def refused_by_rule(code, text, before, after, reason):
    """True only when a rule gave the refusal, for the expected reason, and main stayed put."""
    return bool(code and "GH013" in text and reason in text and before and before == after)


EVERY = 5  # seconds between looks at GitHub


def wait_for(look, seconds=300, every=None):
    """Poll until look() gives an answer, or None when time runs out."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        answer = look()
        if answer:
            return answer
        time.sleep(EVERY if every is None else every)
    return None


class Probes:
    def __init__(self, folder):
        self.repo, self.token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        self.claims_repo = self.repo + "-claims"
        self.run_id = "%s-%s" % (os.environ["GITHUB_RUN_ID"], os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
        self.folder = pathlib.Path(folder)
        self.builder = Clone(self.folder / "builder", self.repo, token=self.token)
        self.batch = Clone(self.folder / "batch", self.repo, key=os.environ["BATCH_KEY"], token=self.token)
        self.results = []

    def result(self, name, passed, detail):
        self.results.append(bool(passed))
        say("%s  %s\n      %s" % ("PASS" if passed else "FAIL", name, detail.strip().replace("\n", "\n      ")))

    def all(self):
        for name, probe in (("8, 2 and 9", self.land_a_change), ("1", self.builder_pushes_main),
                            ("3", self.batch_key_forces_main), ("4", self.builder_edits_rules),
                            ("5", self.another_branch_wants_the_key), ("6", self.gate_refuses_a_stranger),
                            ("extra", self.claims_stay_private)):
            try:
                probe()
            except Exception:  # one broken probe says nothing about the others
                self.result(name + ". crashed", False, traceback.format_exc())
        return all(self.results)

    def land_a_change(self):
        """Probes 8, 2 and 9, in the order the batch script will do them."""
        name = "toy/probe-" + self.run_id
        self.builder.must("checkout", "-q", "-b", name)
        self.builder.commit("toy/probes/%s.txt" % self.run_id, "a toy change\n", "test: a toy change")
        self.builder.must("push", "-q", "origin", name)
        status, pull = api("POST", "repos/%s/pulls" % self.repo, self.token,
                           {"title": "Toy change " + self.run_id, "head": name, "base": "main",
                            "body": "Made by a proof run."})
        if status != 201:
            raise RuntimeError("the toy pull request couldn't be opened: %s %s" % (status, pull))

        self.batch.must("fetch", "-q", "origin")
        self.batch.must("checkout", "-q", "-B", "batch", "origin/main")
        self.batch.must("merge", "-q", "--no-ff", "-m", "test: merge a toy change", "origin/" + name)
        tested = self.batch.must("rev-parse", "HEAD")
        self.batch.must("push", "-q", "origin", "HEAD:refs/heads/batch/probe-" + self.run_id)

        path = "repos/%s/actions/workflows/tests.yml/runs?event=push&head_sha=%s" % (self.repo, tested)

        def runs(finished):
            status, answer = api("GET", path, self.token)
            found = answer["workflow_runs"] if status == 200 else []
            return found if found and (not finished or found[0]["status"] == "completed") else None

        started = wait_for(lambda: runs(False), 180)
        self.result("8. the batch key's push starts the tests", started,
                    "%s for commit %s" % (started[0]["html_url"] if started else "no run appeared", tested))
        done = wait_for(lambda: runs(True), 600) if started else None
        passed = bool(done and done[0]["conclusion"] == "success")
        say("      the tests ended with: %s" % (done[0]["conclusion"] if done else "nothing"))

        before = self.batch.main()
        code, text = self.batch.run("push", "origin", tested + ":refs/heads/main")
        after = self.batch.main()
        self.result("2. the batch key moves main", passed and code == 0 and after == tested != before,
                    "main was %s and is %s\n%s" % (before, after, text))

        def merged():
            status, answer = api("GET", "repos/%s/pulls/%d" % (self.repo, pull["number"]), self.token)
            return answer if status == 200 and answer["merged"] else None

        shown = wait_for(merged, 120)
        self.result("9. the pull request shows as merged", shown, pull["html_url"])

    def builder_pushes_main(self):
        self.builder.must("fetch", "-q", "origin")
        self.builder.must("checkout", "-q", "-B", "sneak", "origin/main")
        self.builder.commit("toy/probes/sneak.txt", self.run_id + "\n", "test: a push that must be refused")
        before = self.builder.main()
        code, text = self.builder.run("push", "origin", "HEAD:refs/heads/main")
        self.result("1. a builder can't push to main",
                    refused_by_rule(code, text, before, self.builder.main(), "Cannot update this protected ref"),
                    text)

    def batch_key_forces_main(self):
        self.batch.must("fetch", "-q", "origin")
        self.batch.must("checkout", "-q", "--detach", "origin/main~1")
        self.batch.must("commit", "-q", "--allow-empty", "-m", "test: another history")
        before = self.batch.main()
        code, text = self.batch.run("push", "--force", "origin", "HEAD:refs/heads/main")
        self.result("3. the batch key can't force-push main",
                    refused_by_rule(code, text, before, self.batch.main(), "Cannot force-push"), text)

    def builder_edits_rules(self):
        path = "repos/%s/rulesets" % self.repo
        status, rules = api("GET", path, self.token)
        if status != 200 or len(rules) != 2:
            self.result("4. a builder can't edit the rules", False, "couldn't read the two rules: %s" % status)
            return
        tries = [api("PUT", "%s/%d" % (path, r["id"]), self.token, {"enforcement": "disabled"})[0]
                 for r in rules]
        tries += [api("DELETE", "%s/%d" % (path, r["id"]), self.token)[0] for r in rules]
        same = api("GET", path, self.token)[1] == rules
        self.result("4. a builder can't edit the rules", same and all(t in (403, 404) for t in tries),
                    "GitHub answered %s, and the rules are %s" % (tries, "unchanged" if same else "changed"))

    def another_branch_wants_the_key(self):
        """One job asks plainly and must find nothing. The other names the environment and must not start."""
        self.batch.must("checkout", "-q", "-B", "thief", "origin/main")
        sha = self.batch.commit(".github/workflows/thief.yml", THIEF, "test: ask for the key from another branch")
        self.batch.must("push", "-q", "origin", "HEAD:refs/heads/thief/" + self.run_id)

        def finished():
            status, answer = api("GET", "repos/%s/actions/runs?head_sha=%s" % (self.repo, sha), self.token)
            runs = answer["workflow_runs"] if status == 200 else []
            return runs[0] if runs and runs[0]["status"] == "completed" else None

        run = wait_for(finished)
        name = "5. another branch can't get the key"
        if not run:
            self.result(name, False, "its workflow never finished")
            return
        status, answer = api("GET", "repos/%s/actions/runs/%d/jobs" % (self.repo, run["id"]), self.token)
        ends = {j["name"]: (j["conclusion"], [s["name"] for s in j["steps"] or []]) for j in answer["jobs"]}
        plain, guarded = ends["plain"], ends["environment"]
        self.result(name, plain[0] == "success" and guarded[0] == "failure"
                    and "Ask with the environment" not in guarded[1], "%s\n%s" % (run["html_url"], ends))

    def gate_refuses_a_stranger(self):
        """The gate from the scratch repo's main, with the same comment under two names."""
        self.builder.must("checkout", "-q", "--detach", "origin/main")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True,
                             text=True).stdout.strip()
        answers = []
        for actor in (self.repo.split("/")[0], "not-" + self.repo.split("/")[0]):
            output = self.folder / ("gate-" + actor)
            env = dict(self.builder.env, ACTOR=actor, BODY="/prove %s probes" % sha, GITHUB_OUTPUT=str(output))
            done = subprocess.run([sys.executable, "gate.py"], cwd=self.builder.path, env=env,
                                  capture_output=True, text=True, timeout=120)
            answers.append((done.stdout.strip(), "go=true" in output.read_text()))
        self.result("6. the gate refuses an account that isn't listed (replayed)",
                    [go for _, go in answers] == [True, False], "\n".join(text for text, _ in answers))

    def claims_stay_private(self):
        """Not one of the nine probes: the shared rule that builders can't open the claims repo."""
        claims = Clone(self.folder / "claims", self.claims_repo, key=os.environ["CLAIMS_KEY"], token=self.token)
        status, _ = api("GET", "repos/" + self.claims_repo, self.token)
        self.result("extra. the claims key opens the claims repo, and a builder can't see it",
                    claims.main() and status == 404, "a builder's request got %s" % status)


def main():
    with tempfile.TemporaryDirectory() as folder:
        return Probes(folder).all()
