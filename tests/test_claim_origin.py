"""Two agents go for one task, and the first one's clone fetches from a copy of the records but pushes to the real ones.
The spec is specs/epic-6/tasks.md, under "The new test".

WARPURSE_UNDER_TEST can name another folder that holds the warpurse package to try.
"""

import pathlib
import re
import shutil
import tempfile
import unittest

from tests.records import TASK, Clock, Records


class ClaimOrigin(unittest.TestCase):
    def test_one_agent_gets_the_task(self):
        clock = Clock()
        self.addCleanup(clock.server_close)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            top = pathlib.Path(folder).resolve()
            records = Records(top, clock)
            git, odd, ordinary, copy = records.git, records.clone, top / "ordinary", top / "copy" / "hub"
            start = records.plant({TASK + "task.json": {}})
            shutil.copytree(records.hub, copy)
            git(top, "clone", "-q", str(records.hub), str(ordinary))
            # The first clone knows its origin from Git's old file, by a short address that stands for two others.
            git(odd, "remote", "remove", "origin")
            (odd / ".git/remotes").mkdir(exist_ok=True)
            (odd / ".git/remotes/origin").write_text("URL: short:hub\nPull: refs/heads/*:refs/remotes/origin/*\n")
            git(odd, "config", "url.%s/.insteadOf" % copy.parent, "short:")
            git(odd, "config", "url.%s/.pushInsteadOf" % top, "short:")

            code, answer, log = records.run("claim", "--agent=first")
            token = re.fullmatch('{"claim": "([a-z0-9]+)"}', answer)
            self.assertTrue(code == 0 and token, "the first agent should get the task: %s\n%s" % (answer, log[-600:]))
            second = records.run("claim", "--agent=second", clone=ordinary)[:2]
            self.assertEqual(second, (3, '{"refused": "taken"}'), "the second agent should be refused")
            self.assertEqual(records.commits(start), [["A %sclaimed-%s.json" % (TASK, token[1])]],
                             "the records should have the first agent's claim and nothing else new")
            self.assertEqual(git(records.hub, "for-each-ref", "--format=%(refname)"), "refs/heads/main",
                             "the records should have no new branch or tag")
            self.assertEqual(git(copy, "for-each-ref", "--format=%(refname) %(objectname)"), "refs/heads/main " + start,
                             "the copy should have nothing new")


if __name__ == "__main__":
    unittest.main()
