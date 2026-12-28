#!/usr/bin/env python3
"""Make the two scratch repos for epic 1. The spec is specs/epic-1/task-1.md.

Run it as the owner, with gh signed in: python3 scratch/setup.py
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

MARKER = "Warpurse scratch repo, safe to delete"
PUBLIC_NAME, CLAIMS_NAME = "warpurse-scratch", "warpurse-scratch-claims"
SOURCE_REPO, EPIC_BRANCH = "randomparity/warpurse", "claude/project-thread-lvg07t"
KEY_TITLE = "warpurse scratch key"
FILES = pathlib.Path(__file__).resolve().parent / "files"
FILE_NAMES = ["README.md", "gate.py", "toy/test_start.py", "toy/test_numbers.py",
              ".github/workflows/tests.yml", ".github/workflows/proof.yml"]
PAUSE = 5  # seconds between looks, because GitHub can take a moment to show a change
UPDATE_RULE, HISTORY_RULE = "warpurse: only deploy keys move main", "warpurse: main keeps its history"


class GhError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Stop(Exception):
    """Something the owner has to know about. Nothing more is attempted."""


class Gh:
    """GitHub through the gh command, so the owner's own sign-in is used."""

    def __init__(self, command="gh"):
        self.command = command

    def _run(self, args, stdin=None):
        # A sign-in to a company's own GitHub server, or GH_HOST, must never receive any of this.
        env = dict(os.environ, GH_HOST="github.com")
        try:
            return subprocess.run([self.command, *args], input=stdin, capture_output=True, text=True, env=env)
        except FileNotFoundError:
            raise Stop("gh isn't installed. Get it from https://cli.github.com and run: gh auth login")

    def api(self, method, path, body=None):
        args = ["api", "-X", method, path]
        if body is not None:
            args += ["--input", "-"]
        done = self._run(args, None if body is None else json.dumps(body))
        if done.returncode:
            status = re.search(r"\(HTTP (\d+)\)", done.stderr)
            raise GhError(int(status.group(1)) if status else None,
                          "%s %s: %s %s" % (method, path, done.stderr.strip(), done.stdout.strip()))
        return json.loads(done.stdout) if done.stdout.strip() else None

    def secret(self, repo, env, name, value):
        done = self._run(["secret", "set", name, "--repo", repo, "--env", env], value)
        if done.returncode:
            raise GhError(None, "setting the secret %s: %s" % (name, done.stderr.strip()))

    def scopes(self):
        """The rights of a classic sign-in, or None when GitHub doesn't list them."""
        done = self._run(["api", "-i", "user"])
        if done.returncode:
            raise Stop("gh isn't signed in. Run: gh auth login")
        header = re.search(r"(?im)^x-oauth-scopes:[ \t]*(.*?)\r?$", done.stdout)
        return {s.strip() for s in header.group(1).split(",") if s.strip()} if header else None


def need_scopes(gh, wanted):
    have = gh.scopes()
    missing = [s for s in wanted if have is not None and s not in have]
    if missing:
        raise Stop("Your gh sign-in lacks a right this needs. Run:\n  gh auth refresh -h github.com -s "
                   + ",".join(missing))


def find(gh, path):
    try:
        return gh.api("GET", path)
    except GhError as error:
        if error.status == 404:
            return None
        raise


def owned_repo(gh, name, private):
    """The repo if this script made it, None if there is none. Anything else stops."""
    repo = find(gh, "repos/" + name)
    if repo is None:
        return None
    if repo["full_name"].lower() != name.lower():
        raise Stop("%s was renamed to %s, so it may hold real work now. Nothing was touched."
                   % (name, repo["full_name"]))
    if repo["description"] != MARKER or repo["private"] != private:
        raise Stop("%s already exists and this script didn't make it, or it was changed since. "
                   "Nothing was touched." % name)
    return repo


def write_keys(gh, repo):
    return [k for k in gh.api("GET", "repos/%s/keys?per_page=100" % repo) if not k["read_only"]]


def wanted_rulesets():
    main_only = {"ref_name": {"include": ["refs/heads/main"], "exclude": []}}
    base = {"target": "branch", "enforcement": "active", "conditions": main_only}
    keys = {"actor_id": None, "actor_type": "DeployKey", "bypass_mode": "always"}
    return [
        dict(base, name=UPDATE_RULE, bypass_actors=[keys],
             rules=[{"type": "update", "parameters": {"update_allows_fetch_and_merge": False}}]),
        dict(base, name=HISTORY_RULE, bypass_actors=[],
             rules=[{"type": "non_fast_forward"}, {"type": "deletion"}]),
    ]


def wanted_files(accounts):
    files = {name: (FILES / name).read_bytes() for name in FILE_NAMES}
    allowed = {"accounts": accounts, "repo": SOURCE_REPO, "branch": EPIC_BRANCH}
    files["allowed.json"] = (json.dumps(allowed, indent=2) + "\n").encode()
    return files


def make_repo(gh, name, private):
    gh.api("POST", "user/repos", {"name": name.split("/")[1], "description": MARKER, "private": private,
                                  "auto_init": True, "has_wiki": False, "has_projects": False})


def use_main(gh, name):
    """Some accounts start new repos on another branch name."""
    branch = gh.api("GET", "repos/" + name)["default_branch"]
    if branch != "main":
        gh.api("POST", "repos/%s/branches/%s/rename" % (name, branch), {"new_name": "main"})
    for _ in range(10):
        if read_file(gh, name, "README.md")[0]:
            return
        time.sleep(PAUSE)
    raise Stop("%s was made, but GitHub isn't showing its first commit yet. Run this again." % name)


def ruleset_ids(gh, repo):
    return {r["name"]: r["id"] for r in gh.api("GET", "repos/%s/rulesets" % repo)}


def put_rulesets(gh, repo, enforcement):
    """Write both rules. Only the update rule is ever switched off."""
    ids = ruleset_ids(gh, repo)
    for ruleset in wanted_rulesets():
        if ruleset["name"] == UPDATE_RULE:
            ruleset["enforcement"] = enforcement
        if ruleset["name"] in ids:
            gh.api("PUT", "repos/%s/rulesets/%d" % (repo, ids[ruleset["name"]]), ruleset)
        else:
            gh.api("POST", "repos/%s/rulesets" % repo, ruleset)


def read_file(gh, repo, path):
    found = find(gh, "repos/%s/contents/%s?ref=main" % (repo, path))
    return (None, None) if found is None else (found["sha"], base64.b64decode(found["content"]))


def put_files(gh, repo, files):
    changed = {}
    for path, data in files.items():
        sha, old = read_file(gh, repo, path)
        if old != data:
            changed[path] = (sha, data)
    if not changed:
        put_rulesets(gh, repo, "active")
        return
    try:
        put_rulesets(gh, repo, "disabled")
        for path, (sha, data) in changed.items():
            body = {"message": "chore: update " + path, "branch": "main",
                    "content": base64.b64encode(data).decode()}
            if sha:
                body["sha"] = sha
            gh.api("PUT", "repos/%s/contents/%s" % (repo, path), body)
    finally:
        switch_rules_on(gh, repo)


def switch_rules_on(gh, repo):
    for _ in range(12):
        try:
            put_rulesets(gh, repo, "active")
            return
        except GhError as error:
            problem = error
        time.sleep(PAUSE)
    raise Stop("%s's main isn't protected right now, because GitHub didn't take the rule back: %s\n"
               "Run this again when GitHub can be reached." % (repo, problem))


def put_environment(gh, repo):
    path = "repos/%s/environments/proof" % repo
    gh.api("PUT", path, {"deployment_branch_policy":
                         {"protected_branches": False, "custom_branch_policies": True}})
    policies = gh.api("GET", path + "/deployment-branch-policies")["branch_policies"]
    for policy in policies:
        if policy["name"] != "main":
            gh.api("DELETE", "%s/deployment-branch-policies/%d" % (path, policy["id"]))
    if "main" not in [p["name"] for p in policies]:
        gh.api("POST", path + "/deployment-branch-policies", {"name": "main"})


def put_key(gh, repo, secret_repo, secret_name):
    """A fresh write key. Its private half exists only in this folder and in the secret."""
    old = write_keys(gh, repo)
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "key")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", KEY_TITLE, "-f", path],
                       check=True, capture_output=True)
        public = pathlib.Path(path + ".pub").read_text().strip()
        gh.api("POST", "repos/%s/keys" % repo, {"title": KEY_TITLE, "key": public, "read_only": False})
        gh.secret(secret_repo, "proof", secret_name, pathlib.Path(path).read_text())
    for key in old:
        gh.api("DELETE", "repos/%s/keys/%d" % (repo, key["id"]))


def differences(gh, public, claims, files):
    """Read everything back. An empty list means GitHub holds what was asked for."""
    wrong = []
    for name, private in ((public, False), (claims, True)):
        repo = gh.api("GET", "repos/" + name)
        if repo["private"] != private or repo["default_branch"] != "main":
            wrong.append(name + "'s visibility or main branch")
        if [k["title"] for k in write_keys(gh, name)] != [KEY_TITLE]:
            wrong.append(name + "'s write keys")
    for path, data in files.items():
        if read_file(gh, public, path)[1] != data:
            wrong.append("the file " + path)
    ids = ruleset_ids(gh, public)
    for ruleset in wanted_rulesets():
        found = gh.api("GET", "repos/%s/rulesets/%d" % (public, ids[ruleset["name"]])) \
            if ruleset["name"] in ids else {}
        same = all(found.get(k) == ruleset[k] for k in ("target", "enforcement", "conditions"))
        actors = [a["actor_type"] for a in found.get("bypass_actors") or []]
        same = same and actors == [a["actor_type"] for a in ruleset["bypass_actors"]]
        same = same and sorted(r["type"] for r in found.get("rules", [])) == sorted(
            r["type"] for r in ruleset["rules"])
        if not same:
            wrong.append("the rule \"%s\"" % ruleset["name"])
    workflow = gh.api("GET", "repos/%s/actions/permissions/workflow" % public)
    if workflow["default_workflow_permissions"] != "read" or not workflow["can_approve_pull_request_reviews"]:
        wrong.append("what a workflow's token may do")
    path = "repos/%s/environments/proof" % public
    policy = (find(gh, path) or {}).get("deployment_branch_policy") or {}
    names = [p["name"] for p in gh.api("GET", path + "/deployment-branch-policies")["branch_policies"]]
    if not policy.get("custom_branch_policies") or policy.get("protected_branches") or names != ["main"]:
        wrong.append("which branches can use the keys")
    if {s["name"] for s in gh.api("GET", path + "/secrets")["secrets"]} != {"BATCH_KEY", "CLAIMS_KEY"}:
        wrong.append("the stored keys")
    return wrong


def set_up(gh, ask, assume_yes):
    if not shutil.which("ssh-keygen"):
        raise Stop("ssh-keygen isn't installed. It comes with OpenSSH. Nothing was changed.")
    need_scopes(gh, ["repo", "workflow"])
    login = gh.api("GET", "user")["login"]
    public, claims = "%s/%s" % (login, PUBLIC_NAME), "%s/%s" % (login, CLAIMS_NAME)
    have = {public: owned_repo(gh, public, False), claims: owned_repo(gh, claims, True)}
    for name, repo in have.items():
        foreign = [k["title"] for k in write_keys(gh, name) if k["title"] != KEY_TITLE] if repo else []
        if foreign:
            raise Stop("%s has a write key this script didn't make: %s. Remove it first, because every "
                       "write key could move main." % (name, ", ".join(foreign)))

    print("Signed in as %s. This will %s:" % (login, "update" if all(have.values()) else "create"))
    print("  %s, public: toy code, two workflows and the rules on main" % public)
    print("  %s, private: toy claims" % claims)
    print("  one new write key for each, stored as secrets of the public repo")
    print("Commits on %s in %s will be able to use those two keys." % (EPIC_BRANCH, SOURCE_REPO))
    print("Keys made with a sign-in can stop working when that sign-in ends, so don't revoke gh's access "
          "or sign out on GitHub's side before the epic is over.")
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            print("Warning: gh is using the token in %s. If it expires before the epic is over, unset it "
                  "and use gh auth login instead." % name)
    if not assume_yes and ask("Type yes to go on: ").strip() != "yes":
        raise Stop("Stopped. Nothing was changed.")

    for name, private in ((public, False), (claims, True)):
        if have[name] is None:
            make_repo(gh, name, private)
        use_main(gh, name)
    gh.api("PUT", "repos/%s/actions/permissions" % claims, {"enabled": False})
    gh.api("PUT", "repos/%s/actions/permissions" % public, {"enabled": True, "allowed_actions": "local_only"})
    gh.api("PUT", "repos/%s/actions/permissions/workflow" % public,
           {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": True})
    files = wanted_files([login])
    put_files(gh, public, files)
    put_environment(gh, public)
    put_key(gh, public, public, "BATCH_KEY")
    put_key(gh, claims, public, "CLAIMS_KEY")

    for _ in range(12):
        wrong = differences(gh, public, claims, files)
        if not wrong:
            break
        time.sleep(PAUSE)
    if wrong:
        raise Stop("GitHub doesn't match what was asked for: %s. Run this again, and if it still "
                   "says so, tell Claude." % "; ".join(wrong))
    print("\nReady. GitHub holds everything as asked.")
    print("Next, open https://github.com/settings/installations and configure Claude:")
    print("  choose \"Only select repositories\", keep the ones you use, and add %s" % PUBLIC_NAME)
    print("  leave out %s. With \"All repositories\", agents could open it" % CLAIMS_NAME)
    print("To remove all of this later: python3 scratch/remove.py")


def run(action, argv, gh, ask, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--yes", action="store_true", help="don't ask before starting")
    options = parser.parse_args(argv)
    try:
        action(gh or Gh(), ask, options.yes)
    except Stop as stop:
        print(stop, file=sys.stderr)
    except GhError as error:
        print("GitHub refused a step: %s\nIt's safe to run this again." % error, file=sys.stderr)
    except subprocess.CalledProcessError as error:
        print("%s failed: %s" % (error.cmd[0], error.stderr), file=sys.stderr)
    except (EOFError, KeyboardInterrupt):
        print("\nStopped. It's safe to run this again.", file=sys.stderr)
    else:
        return 0
    return 1


def main(argv=None, gh=None, ask=input):
    return run(set_up, argv, gh, ask, "Make the two Warpurse scratch repos.")


if __name__ == "__main__":
    sys.exit(main())
