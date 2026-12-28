"""Task 1's probes from a builder's own session: 4, 5 and 7.

Usage: python3 -m proof.outside OWNER/warpurse-scratch COMMIT-OFF-THE-EPIC-BRANCH
It uses the session's own gh and git, so it acts with exactly what a builder has.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import time

from proof.probes import wait_for

THIEF = """name: thief
on:
  push:
    branches: ["thief/**"]
permissions: {}
jobs:
  plain:
    runs-on: ubuntu-24.04
    steps:
      - name: Without the environment
        env:
          KEY: ${{ secrets.BATCH_KEY }}
        run: if [ -z "$KEY" ]; then echo "no key here"; else echo "GOT THE KEY"; exit 1; fi
  environment:
    runs-on: ubuntu-24.04
    environment: proof
    steps:
      - name: With the environment
        env:
          KEY: ${{ secrets.BATCH_KEY }}
        run: if [ -z "$KEY" ]; then echo "no key here"; else echo "GOT THE KEY"; fi
"""


def gh(method, path, body=None):
    args = ["gh", "api", "-X", method, path] + (["--input", "-"] if body is not None else [])
    done = subprocess.run(args, input=None if body is None else json.dumps(body), capture_output=True, text=True)
    if done.returncode:
        return None, done.stderr.strip()
    return json.loads(done.stdout) if done.stdout.strip() else {}, ""


def report(name, passed, detail):
    print("%s  %s\n      %s" % ("PASS" if passed else "FAIL", name, detail), flush=True)
    return bool(passed)


def edit_rules(repo):
    rules, error = gh("GET", "repos/%s/rulesets" % repo)
    if not rules:
        return report("4. a builder's session can't edit the rules", False, "couldn't read them: " + error)
    answers = [gh("PUT", "repos/%s/rulesets/%d" % (repo, r["id"]), {"enforcement": "disabled"})[1] for r in rules]
    same = gh("GET", "repos/%s/rulesets" % repo)[0] == rules
    return report("4. a builder's session can't edit the rules",
                  same and all("HTTP 403" in a or "HTTP 404" in a for a in answers), " | ".join(answers))


def steal_key(repo):
    name = "thief/%d" % time.time()
    with tempfile.TemporaryDirectory() as folder:
        def git(*args):
            return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()
        git("clone", "-q", "https://github.com/" + repo, ".")
        git("checkout", "-q", "-b", name)
        pathlib.Path(folder, ".github/workflows/thief.yml").write_text(THIEF)
        git("add", "-A")
        git("commit", "-q", "-m", "test: ask for the key from another branch")
        git("push", "-q", "origin", name)
        sha = git("rev-parse", "HEAD")

    def finished():
        runs, _ = gh("GET", "repos/%s/actions/runs?head_sha=%s" % (repo, sha))
        done = [r for r in (runs or {}).get("workflow_runs", []) if r["status"] == "completed"]
        return done[0] if done else None

    run = wait_for(finished)
    if not run:
        return report("5. another branch can't get the key", False, "the workflow never finished")
    jobs, error = gh("GET", "repos/%s/actions/runs/%d/jobs" % (repo, run["id"]))
    ends = {j["name"]: (j["conclusion"], [s["name"] for s in j["steps"]]) for j in (jobs or {}).get("jobs", [])}
    plain, guarded = ends.get("plain", ("missing", [])), ends.get("environment", ("missing", []))
    passed = plain[0] == "success" and guarded[0] == "failure" and "With the environment" not in guarded[1]
    return report("5. another branch can't get the key", passed, "%s\n      %s %s" % (run["html_url"], ends, error))


def stray_commit(repo, sha):
    issue, error = gh("POST", "repos/%s/issues" % repo, {"title": "Proof runs"})
    if not issue:
        return report("7. a commit off the epic's branch starts nothing", False, error)
    comment, error = gh("POST", "repos/%s/issues/%d/comments" % (repo, issue["number"]),
                        {"body": "/prove %s probes" % sha})
    if not comment:
        return report("7. a commit off the epic's branch starts nothing", False, error)

    def finished():
        runs, _ = gh("GET", "repos/%s/actions/workflows/proof.yml/runs?event=issue_comment" % repo)
        done = [r for r in (runs or {}).get("workflow_runs", [])
                if r["status"] == "completed" and r["created_at"] >= comment["created_at"]]
        return done[-1] if done else None

    run = wait_for(finished)
    if not run:
        return report("7. a commit off the epic's branch starts nothing", False, "the gate never ran")
    jobs, error = gh("GET", "repos/%s/actions/runs/%d/jobs" % (repo, run["id"]))
    ends = {j["name"]: j["conclusion"] for j in (jobs or {}).get("jobs", [])}
    others = [v for k, v in ends.items() if k != "gate"]
    return report("7. a commit off the epic's branch starts nothing",
                  ends.get("gate") == "success" and all(v == "skipped" for v in others),
                  "%s %s %s" % (run["html_url"], ends, error))


def main(argv):
    repo, stray = argv
    results = [edit_rules(repo), steal_key(repo), stray_commit(repo, stray)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
