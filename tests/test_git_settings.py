"""Unusual Git settings in the clone don't change what claim, alive and finish move or push.
The spec is specs/epic-6/tasks.md, and it has a letter for each clone.

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import json
import pathlib
import re
import tempfile
import unittest

from tests.records import TASK, Clock, Records

CASES = {"A": ("remote.origin.fetch", "+refs/heads/*:refs/heads/*"),
         "B": ("remote.origin.fetch", "refs/heads/*:refs/heads/*"),
         "C": ("push.followTags", "true"),
         "D": ("push.recurseSubmodules", "only"),
         "E": ("remote.origin.fetch", "refs/heads/*:refs/heads/gh/*")}
SHA = "0123456789" * 4
REFS = "for-each-ref", "--format=%(refname)%09%(objectname) %(contents:subject)"


class GitSettings(unittest.TestCase):
    def make(self, case, top):
        """Return the records, with a clone whose local main and gh/main hold an unpushed commit."""
        records = Records(top, self.clock)
        git, clone = records.git, records.clone
        records.plant({TASK + "task.json": {}})
        git(clone, "pull", "-q", "origin", "main")
        git(clone, "tag", "-a", "-m", "a local tag", "v1")
        git(clone, "commit", "-q", "--allow-empty", "-m", "unpushed")
        git(clone, "branch", "gh/main")
        git(clone, "checkout", "-q", "-b", "side")
        records.plant({"toy/e1/t2/task.json": {}})  # so GitHub's main moves on
        git(clone, "config", *CASES[case])
        return records

    def state(self, records):
        """Everything the commands have to leave alone, by name. A file that was changed and put back shows too, by its
        time of change."""
        state = {"the clone's " + line.split("\t")[0]: line.split("\t")[1]
                 for line in records.git(records.clone, *REFS, "refs/heads", "refs/tags").splitlines()}
        state["the current branch"] = (records.clone / ".git/HEAD").read_text()
        for name, path in {"the settings file": "config", "the file of local main": "refs/heads/main",
                           "the history of local main": "logs/refs/heads/main"}.items():
            file = records.clone / ".git" / path
            state[name] = (file.read_text(), file.stat().st_ino, file.stat().st_ctime_ns) if file.exists() else None
        for line in records.git(records.hub, *REFS).splitlines():
            ref, what = line.split("\t")
            if ref != "refs/heads/main":  # which has to move, and is checked by what was added
                state["GitHub's " + ref] = what
        return state

    def problems(self, case, top):
        records = self.make(case, top)
        before, token = self.state(records), "none"
        for command, word, file, options in (
                ("claim", "claim", "claimed-%s.json", ["--agent=a"]),
                ("alive", "alive", "alive-%s-[a-z0-9]+.json", ["--claim=%s"]),
                ("finish", "finished", "finished-%s.json", ["--claim=%s", "--commit=" + SHA])):
            main = records.git(records.hub, "rev-parse", "main")
            code, out, err = records.run(command, *[option.replace("%s", token) for option in options])
            if command == "claim":
                token = (re.findall(r'^{"claim": "([a-z0-9]+)"}$', out) or [token])[0]
            after, added = self.state(records), records.commits(main)
            found = ["%s was %r and is now %r" % (name, before.get(name), after.get(name))
                     for name in sorted(before | after) if before.get(name) != after.get(name)]
            if (code, out) != (0, json.dumps({word: token})):
                found.append("it said %s with exit code %s" % (out or "nothing", code))
            if [len(commit) for commit in added] != [1] or not re.fullmatch(
                    re.escape("A " + TASK) + (file % token).replace(".json", r"\.json"), added[0][0]):
                found.append("GitHub got %s, not just this command's record" % (added or "nothing"))
            if found:
                return "\n- ".join(["%s with %s = %s:" % (command, *CASES[case]), *found]) + "\nIt logged:\n" + err[-600:]

    def test_unusual_settings_change_nothing(self):
        self.clock = Clock()
        self.addCleanup(self.clock.server_close)
        for case in CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
                if problems := self.problems(case, pathlib.Path(top).resolve()):
                    self.fail(problems)
