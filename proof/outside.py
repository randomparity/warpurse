"""Task 1's probes from a builder's own session: 4 and 7, and whether the claims repo stays shut.

Usage: python3 -m proof.outside OWNER/warpurse-scratch COMMIT-OFF-THE-EPIC-BRANCH
It uses the session's own gh and git, so it acts with exactly what a builder has.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys

from proof.probes import wait_for


def refused_by_github(error):
    """GitHub's own refusal. A proxy's or a lost connection says nothing about GitHub."""
    return bool(re.search(r"(Resource not accessible by \w|Must have admin rights|Not Found).*\(HTTP 40[34]\)", error))


def gh(method, path, body=None):
    args = ["gh", "api", "-X", method, path] + (["--input", "-"] if body is not None else [])
    done = subprocess.run(args, input=None if body is None else json.dumps(body), capture_output=True, text=True)
    if done.returncode:
        return None, done.stderr.strip() or "no answer"
    return json.loads(done.stdout) if done.stdout.strip() else {}, ""


def report(name, passed, detail):
    print("%s  %s\n      %s" % ("PASS" if passed else "FAIL", name, detail), flush=True)
    return bool(passed)


def edit_rules(repo):
    name = "4. a builder's session can't edit the rules"
    rules, error = gh("GET", "repos/%s/rulesets" % repo)
    if not rules:
        return report(name, False, "couldn't read them: " + error)
    errors = [gh("PUT", "repos/%s/rulesets/%d" % (repo, r["id"]), {"enforcement": "disabled"})[1] for r in rules]
    same = gh("GET", "repos/%s/rulesets" % repo)[0] == rules
    if same and all(errors) and not all(map(refused_by_github, errors)):
        return report(name, False, "not tested, because something other than GitHub refused: " + " | ".join(errors))
    return report(name, same and all(map(refused_by_github, errors)), " | ".join(errors))


def claims_are_shut(repo):
    name = "extra. a builder's session can't open the claims repo"
    answer, error = gh("GET", "repos/%s-claims" % repo)
    if answer is None and not refused_by_github(error):
        return report(name, False, "not tested, because something other than GitHub refused: " + error)
    return report(name, answer is None, error or "it could read " + str(answer.get("full_name")))


def stray_commit(repo, sha):
    name = "7. a commit off the epic's branch starts nothing"
    allowed, error = gh("GET", "repos/%s/contents/allowed.json?ref=main" % repo)
    if not allowed:
        return report(name, False, error)
    accounts = json.loads(base64.b64decode(allowed["content"]))["accounts"]
    issue, error = gh("POST", "repos/%s/issues" % repo, {"title": "Proof runs"})
    if not issue:
        return report(name, False, error)
    comment, error = gh("POST", "repos/%s/issues/%d/comments" % (repo, issue["number"]),
                        {"body": "/prove %s probes" % sha})
    if not comment:
        return report(name, False, error)
    if comment["user"]["login"] not in accounts:
        return report(name, False, "not tested, because %s isn't on the list" % comment["user"]["login"])

    def finished():
        runs, _ = gh("GET", "repos/%s/actions/workflows/proof.yml/runs?event=issue_comment" % repo)
        done = [r for r in (runs or {}).get("workflow_runs", [])
                if r["status"] == "completed" and r["created_at"] >= comment["created_at"]]
        return done[-1] if done else None

    run = wait_for(finished)
    if not run:
        return report(name, False, "the gate never ran")
    jobs, error = gh("GET", "repos/%s/actions/runs/%d/jobs" % (repo, run["id"]))
    ends = {j["name"]: j["conclusion"] for j in (jobs or {}).get("jobs", [])}
    others = [v for k, v in ends.items() if k != "gate"]
    return report(name, ends.get("gate") == "success" and all(v == "skipped" for v in others),
                  "%s %s %s\n      The gate's log must say: the commit isn't on the epic's branch"
                  % (run["html_url"], ends, error))


def main(argv):
    repo, stray = argv
    results = [edit_rules(repo), claims_are_shut(repo), stray_commit(repo, stray)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
