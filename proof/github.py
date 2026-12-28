"""Git and GitHub access inside a proof run: one person per credential."""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import urllib.error
import urllib.request


SECRETS = ("BATCH_KEY", "CLAIMS_KEY", "GITHUB_TOKEN")


def clean(text):
    """Take out every key, the token, and whatever an address carries before its host."""
    for name in SECRETS:
        for line in os.environ.get(name, "").splitlines():
            if len(line) >= 4:
                text = text.replace(line, "[secret]")
    return re.sub(r"://[^/\s@]+@", "://", text)


def say(text):
    print(clean(text), flush=True)


def api(method, path, token=None, body=None):
    """Return (status, answer). A lost connection raises, so it can't look like a refusal."""
    request = urllib.request.Request("https://api.github.com/" + path, method=method,
                                     data=None if body is None else json.dumps(body).encode())
    request.add_header("Accept", "application/vnd.github+json")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            text = answer.read()
            return answer.status, json.loads(text) if text else None
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace")


class Clone:
    """A clone that pushes either with a deploy key or with the builder's token."""

    def __init__(self, folder, repo, key=None, token=None, url=None):
        self.folder, self.repo = pathlib.Path(folder), repo
        self.env = dict(os.environ, GIT_TERMINAL_PROMPT="0",
                        GIT_AUTHOR_NAME="warpurse proof", GIT_AUTHOR_EMAIL="proof@example.invalid",
                        GIT_COMMITTER_NAME="warpurse proof", GIT_COMMITTER_EMAIL="proof@example.invalid")
        for name in SECRETS:
            self.env.pop(name, None)
        self.folder.mkdir(parents=True)
        if key:
            keyfile, hosts = self.folder / "key", self.folder / "known_hosts"
            keyfile.touch(mode=0o600)
            keyfile.write_text(key if key.endswith("\n") else key + "\n")
            status, meta = api("GET", "meta", token)
            if status != 200:
                raise RuntimeError("can't read GitHub's host keys: %s" % status)
            hosts.write_text("".join("github.com %s\n" % k for k in meta["ssh_keys"]))
            self.env["GIT_SSH_COMMAND"] = (
                "ssh -i '%s' -o IdentitiesOnly=yes -o UserKnownHostsFile='%s' "
                "-o StrictHostKeyChecking=yes -o BatchMode=yes" % (keyfile, hosts))
            url = "git@github.com:%s.git" % repo
        elif not url:
            url = "https://x-access-token:%s@github.com/%s" % (token, repo)
        self.path = self.folder / "repo"
        self.must("clone", "-q", url, str(self.path), cwd=self.folder)
        # Kept in the clone too, so that a command given only its path can commit and push.
        for name, value in (("user.name", self.env["GIT_AUTHOR_NAME"]), ("user.email", self.env["GIT_AUTHOR_EMAIL"]),
                            ("core.sshCommand", self.env.get("GIT_SSH_COMMAND", "ssh"))):
            self.must("config", name, value)

    def run(self, *args, cwd=None):
        """Return (exit code, everything git said)."""
        done = subprocess.run(["git", *args], cwd=cwd or self.path, env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        return done.returncode, done.stdout

    def must(self, *args, cwd=None):
        code, text = self.run(*args, cwd=cwd)
        if code:
            raise RuntimeError("git %s failed: %s" % (args[0], text))
        return text.strip()

    def main(self):
        """Where GitHub says main is, or an empty string when it can't be read."""
        code, text = self.run("ls-remote", "origin", "refs/heads/main")
        return text.split("\t")[0] if code == 0 and text else ""

    def commit(self, path, text, message):
        file = self.path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        self.must("add", path)
        self.must("commit", "-q", "-m", message)
        return self.must("rev-parse", "HEAD")
