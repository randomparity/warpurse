"""Two bare repos that stand in for the scratch repos on GitHub."""

import json
import pathlib
import subprocess
from unittest import mock

from proof import checks, install
from proof.github import Clone

REPO = "x/scratch"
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

    def __init__(self, folder):
        self.folder = pathlib.Path(folder)
        subprocess.run(["git", "init", "-q", "-b", "epic", str(self.folder / "source")], check=True)
        source = self.git(self.folder / "source")
        source("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x")
        self.version = source("rev-parse", "HEAD")
        for name in (REPO, REPO + "-claims"):
            bare = self.bare(name)
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
            (bare / "hooks" / "pre-receive").write_text(RULE)
            (bare / "hooks" / "pre-receive").chmod(0o755)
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

    def patches(self, **secrets):
        env = {"GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "5", "GITHUB_RUN_ATTEMPT": "1",
               "GATE_URL": str(self.folder / "source"), "BATCH_KEY": "batch-key", "CLAIMS_KEY": "claims-key",
               "GITHUB_TOKEN": "the-token"}
        return [mock.patch.dict("os.environ", dict(env, **secrets)),
                mock.patch.multiple(checks, Clone=self.clone, LEAD=4, QUIET=0, POLL=0.3),
                mock.patch.object(install, "version", lambda: self.version)]
