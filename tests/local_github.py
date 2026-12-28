"""Two bare repos and a small API that stand in for the scratch repos on GitHub."""

import calendar
import json
import pathlib
import re
import subprocess
import time
from unittest import mock

from proof import checks, install, probes
from proof.github import Clone

REPO = "x/scratch"
RECEIVED = """#!/bin/sh
while read old new ref; do echo "$old $new $ref $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> pushes; done
"""
RULE = """#!/bin/sh
while read old new ref; do
  if [ -n "$BUILDER" ] && [ "$ref" = refs/heads/main ]; then
    echo "error: GH013: Repository rule violations found for $ref." >&2
    echo "- Cannot update this protected ref." >&2
    exit 1
  fi
done
"""


class LocalGitHub:
    """Start it with patches(), which also shortens every wait."""

    testing = 1  # seconds the tests take

    def __init__(self, folder):
        self.folder, self.pulls = pathlib.Path(folder), []
        subprocess.run(["git", "init", "-q", "-b", "epic", str(self.folder / "source")], check=True)
        source = self.git(self.folder / "source")
        source("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x")
        self.version = source("rev-parse", "HEAD")
        for name in (REPO, REPO + "-claims"):
            bare = self.bare(name)
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
            for hook, text in (("post-receive", RECEIVED), ("pre-receive", RULE)):
                (bare / "hooks" / hook).write_text(text)
                (bare / "hooks" / hook).chmod(0o755)
            (bare / "pushes").touch()
            first = Clone(self.folder / ("first-" + bare.name), name, url=str(bare))
            first.run("checkout", "-q", "-b", "main")
            first.commit("allowed.json", json.dumps({"accounts": ["dave"], "repo": "x/warpurse", "branch": "epic"}), "a")
            first.must("push", "-q", "origin", "main")

    @staticmethod
    def git(folder):
        return lambda *args: subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True,
                                            text=True).stdout.strip()

    def bare(self, repo):
        return self.folder / (repo.replace("/", "-") + ".git")

    def clone(self, folder, repo, key=None, token=None, url=None):
        """A clone without a key is a builder's, and the rule on main stops it."""
        made = Clone(folder, repo, url=url or self.bare(repo).as_uri())
        made.env.update({} if key else {"BUILDER": "1"})
        return made

    def pushes(self, prefix):
        rows = [line.split() for line in (self.bare(REPO) / "pushes").read_text().splitlines()]
        return [row for row in rows if row[2].startswith(prefix) and row[1].strip("0")]

    def conclusion(self, sha):
        git = self.git(self.bare(REPO))
        files = git("ls-tree", "-r", "--name-only", sha, "toy/numbers/").splitlines()
        good = all(re.fullmatch("[0-9]{1,2}", git("show", sha + ":" + name)) for name in files)
        return "success" if good else "failure"

    def api(self, method, path, token=None, body=None):
        path = path.split("repos/%s/" % REPO)[1]
        if (method, path) == ("POST", "pulls"):
            self.pulls.append(body["head"])
            return 201, {"number": len(self.pulls)}
        if path.startswith("pulls/"):
            head = "refs/heads/" + self.pulls[int(path[6:]) - 1]
            return 200, {"merged": subprocess.run(["git", "merge-base", "--is-ancestor", head, "main"],
                                                  cwd=self.bare(REPO)).returncode == 0}
        if path.startswith("activity"):
            return 200, [{"before": old, "after": new, "timestamp": at}
                         for old, new, _, at in reversed(self.pushes("refs/heads/main"))]
        runs, jobs = [], {}
        for number, (_, new, _, at) in enumerate(self.pushes("refs/heads/batch/"), 1):
            ends = calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ")) + self.testing
            over = time.time() >= ends
            jobs[str(number)] = [{"name": "all tests", "conclusion": self.conclusion(new) if over else None,
                                  "completed_at": checks.stamp(ends) if over else None}]
            runs.insert(0, {"id": number, "head_sha": new, "run_attempt": 1, "html_url": "run/%d" % number,
                            "status": "completed" if over else "in_progress",
                            "conclusion": jobs[str(number)][0]["conclusion"]})
        if path.startswith("actions/runs/"):
            return 200, {"jobs": jobs[path.split("/")[2]]}
        wanted = re.search("head_sha=(.*)", path)
        return 200, {"workflow_runs": [r for r in runs if not wanted or r["head_sha"] == wanted.group(1)]}

    def patches(self, **secrets):
        env = {"GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "5", "GITHUB_RUN_ATTEMPT": "1",
               "GATE_URL": str(self.folder / "source"), "BATCH_KEY": "batch-key", "CLAIMS_KEY": "claims-key",
               "GITHUB_TOKEN": "the-token"}
        return [mock.patch.dict("os.environ", dict(env, **secrets)),
                mock.patch.multiple(checks, Clone=self.clone, api=self.api, LEAD=1, QUIET=0, POLL=0.1, GRACE=1),
                mock.patch.multiple(install, Clone=self.clone, PAUSE=0, version=lambda: self.version),
                mock.patch.object(probes, "EVERY", 0.1)]
