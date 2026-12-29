"""Task 3's one test: claim, alive and finish work in six more unusual Git setups, and stay out of other repos.
The spec is specs/epic-4/tasks.md, and it has a letter for each setup.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import json
import os
import pathlib
import re
import shutil
import tempfile
import unittest
from unittest import mock

from tests.records import TASK, Clock, Records

SHA = "0123456789" * 4
SECRET = "user:pa55word@host"  # a folder in the address of origin, which stands where a password would
ALL = "+refs/heads/*:refs/heads/*"  # moves every local branch
COMMANDS = (("claim", "claim", "claimed-%s.json", ["--agent=a"]),
            ("alive", "alive", "alive-%s-[a-z0-9]+.json", ["--claim=%s"]),
            ("finish", "finished", "finished-%s.json", ["--claim=%s", "--commit=" + SHA]))
GIT = "#!/bin/sh\nprintf '%%s\\n' \"$@\" >> '%s'\n%s\nexec '%s' \"$@\"\n"  # writes down what it's given, then runs git
OLD = ("unset GIT_CONFIG_COUNT\nfor word; do case $word in --config-env*)\n"
       "echo \"unknown option: $word\" >&2; exit 129;; esac; done")
ASCII = {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
SENT = "#!/bin/sh\ntee -a '%s' | \"$@\"\n"  # writes down which commits a download is made from


class Setup:
    """A records repo and its clone, whose local main holds an unpushed commit, in one of the spec's setups. The
    commands alone get what's in env."""

    def __init__(self, letter, top, clock):
        self.records, self.top, self.env, self.repos = Records(top, clock), top, {}, []
        self.given, self.asked, self.sent, self.old_files = top / "given", top / "asked", set(), None
        git, clone = self.records.git, self.records.clone
        self.records.plant({TASK + "task.json": {}})
        git(clone, "pull", "-q", "origin", "main")
        git(clone, "commit", "-q", "--allow-empty", "-m", "unpushed")
        git(clone, "checkout", "-q", "-b", "side")
        self.records.plant({"toy/e1/t2/task.json": {}})  # so GitHub's main moves on
        getattr(self, "setup_" + letter)(git, clone)

    def setup_E(self, git, clone):
        (self.top / "other").mkdir()
        other = Records(self.top / "other", self.records.clock)
        other.plant({TASK + "task.json": {}})
        self.repos = [other.hub, other.clone / ".git"]
        self.env["GIT_CONFIG"] = str(other.clone / ".git/config")

    def setup_F(self, git, clone):
        git(clone, "remote", "set-url", "origin", self.address(SECRET))
        git(clone, "config", "remote.origin.fetch", ALL)
        self.stand_in(OLD)

    def setup_G(self, git, clone):
        git(clone, "config", "--remove-section", "remote.origin")
        (clone / ".git/remotes").mkdir(exist_ok=True)
        (clone / ".git/remotes/origin").write_text("URL: %s\nPull: %s\n" % (self.address(SECRET), ALL))
        self.stand_in("")

    def setup_H(self, git, clone):
        git(clone, "remote", "set-url", "origin", self.address(os.fsdecode(b"h\xf6f")))

    def setup_I(self, git, clone):
        git(clone, "remote", "set-url", "origin", self.address(os.fsdecode("h\u00f4f".encode())))
        self.env.update(ASCII)

    def setup_J(self, git, clone):
        for number in range(50):
            self.records.plant({"toy/e2/t%d/task.json" % number: {}})
        (self.top / "sent").write_text(SENT % self.asked)
        (self.top / "sent").chmod(0o755)
        (self.top / "settings").write_text('[uploadpack]\npackObjectsHook = "%s"\n' % (self.top / "sent"))
        self.env["GIT_CONFIG_GLOBAL"] = str(self.top / "settings")

    def setup_J_locked(self, git, clone):
        """The first look, which is refused, shows which files the commands keep in the clone."""
        self.setup_J(git, clone)
        self.old_files = self.files()
        self.run("alive", "--claim=none")

    def address(self, folder):
        """Return an address of the records repo that goes through a folder of this name."""
        (self.top / folder).symlink_to(self.top)
        return str(self.top / folder / "hub")

    def stand_in(self, more):
        (self.top / "bin").mkdir()
        (self.top / "bin/git").write_text(GIT % (self.given, more, shutil.which("git")))
        (self.top / "bin/git").chmod(0o755)
        self.env["PATH"] = "%s:%s" % (self.top / "bin", os.environ["PATH"])

    def files(self):
        folder = self.records.clone / ".git"
        return {path for path in folder.rglob("*") if path.is_file() and folder / "objects" not in path.parents}

    def run(self, command, *options):
        with mock.patch.dict(self.records.env, self.env):
            return self.records.run(command, *options)

    def before(self):
        """What happens before each command: in J GitHub's main moves on, and somebody may have left locks behind."""
        if "GIT_CONFIG_GLOBAL" in self.env:
            self.records.git(self.records.seed, "pull", "-q", "origin", "main")
            self.records.plant({"toy/e3/%d/task.json" % len(self.sent): {}})
            self.asked.unlink(missing_ok=True)
        if self.old_files is not None:
            for path in self.files() - self.old_files:
                if path.suffix != ".lock":
                    path.with_name(path.name + ".lock").touch()

    def state(self):
        """Everything the commands have to leave alone, by name."""
        clone, refs = self.records.clone, ("for-each-ref", "--format=%(refname) %(objectname)")
        state = {str(file): file.read_bytes() for file in (clone / ".git/HEAD", clone / ".git/config")}
        state["the clone's branches and tags"] = self.records.git(clone, *refs, "refs/heads", "refs/tags")
        state["GitHub's other branches and tags"] = re.sub(
            "(?m)^refs/heads/main .*", "", self.records.git(self.records.hub, *refs))
        state.update((str(repo), self.records.git(repo, *refs)) for repo in self.repos)
        return state

    def downloads(self):
        """Return what's wrong with what this command downloaded in J."""
        if "GIT_CONFIG_GLOBAL" not in self.env:
            return []
        asked = self.asked.read_text() if self.asked.exists() else ""
        now = set()
        for request in filter(str.strip, asked.split("\n\n")):  # the commits to send, and after --not those it has
            wanted, _, had = request.partition("--not")
            now.update(line.split(" ")[0] for line in self.records.git(
                self.records.hub, "rev-list", "--objects", *wanted.split(), "--not", *had.split()).splitlines())
        again, self.sent = now & self.sent, self.sent | now
        if not now:
            return ["it downloaded nothing, though GitHub's main had moved on"]
        return ["it downloaded %d objects again" % len(again)] if again and self.old_files is None else []


class GitSetups(unittest.TestCase):
    def problems(self, letter, top):
        setup, token = Setup(letter, top, self.clock), "none"
        records = setup.records
        for command, word, file, options in COMMANDS:
            setup.before()
            before, main = setup.state(), records.git(records.hub, "rev-parse", "main")
            code, out, err = setup.run(command, *[option.replace("%s", token) for option in options])
            if command == "claim":
                token = (re.findall(r'^{"claim": "([a-z0-9]+)"}$', out) or [token])[0]
            after, added = setup.state(), records.commits(main)
            found = ["%s was %r and is now %r" % (name, before[name], after[name])
                     for name in before if before[name] != after[name]]
            if (code, out) != (0, json.dumps({word: token})):
                found.append("it said %s with exit code %s" % (out or "nothing", code))
            if [len(commit) for commit in added] != [1] or not re.fullmatch(
                    re.escape("A " + TASK) + (file % token).replace(".json", r"\.json"), added[0][0]):
                found.append("GitHub got %s, not just this command's record" % (added or "nothing"))
            if setup.given.exists() and SECRET in setup.given.read_text():
                found.append("the password was on a command line")
            found += setup.downloads()
            if found:
                return "\n- ".join(["%s in setup %s:" % (command, letter), *found]) + "\nIt logged:\n" + err[-600:]

    def test_unusual_setups_work(self):
        self.clock = Clock()
        self.addCleanup(self.clock.server_close)
        for letter in ("E", "F", "G", "H", "I", "J", "J_locked"):
            with self.subTest(setup=letter), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
                if problems := self.problems(letter, pathlib.Path(top).resolve()):
                    self.fail(problems)


if __name__ == "__main__":
    unittest.main()
