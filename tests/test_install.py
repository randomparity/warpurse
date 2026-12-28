"""Putting corrected fixed files on the scratch repo's main, against a local repo."""

import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from proof import install
from proof.github import Clone
from scratch import setup


class Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.bare = self.root / "scratch.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.bare)], check=True)
        first = Clone(self.root / "first", "x/scratch", url=str(self.bare))
        first.run("checkout", "-q", "-b", "main")
        for name in setup.FILE_NAMES:
            first.commit(name, (setup.FILES / name).read_text(), "add")
        first.commit("allowed.json", "{}\n", "add")
        first.commit("toy/other.txt", "keep me\n", "add")
        first.must("push", "-q", "origin", "main")
        self.clones = 0

    def clone(self):
        self.clones += 1
        return Clone(self.root / ("c%d" % self.clones), "x/scratch", url=str(self.bare))

    def on_main(self, name):
        return self.clone().must("show", "origin/main:" + name)

    def test_nothing_to_do(self):
        clone = self.clone()
        before = clone.main()
        self.assertEqual(install.install(clone), [])
        self.assertEqual(clone.main(), before)

    def test_an_old_file_is_replaced_and_nothing_else(self):
        old = self.clone()
        old.commit("gate.py", "old\n", "an old gate")
        old.must("push", "-q", "origin", "HEAD:main")
        before = old.main()
        clone = self.clone()
        self.assertEqual(install.install(clone), ["gate.py"])
        self.assertEqual(self.on_main("gate.py"), (setup.FILES / "gate.py").read_text().strip())
        self.assertEqual(self.on_main("allowed.json"), "{}")
        self.assertEqual(self.on_main("toy/other.txt"), "keep me")
        self.assertEqual(clone.must("rev-parse", "HEAD~1"), before)

    def test_a_refused_push_is_an_error(self):
        old = self.clone()
        old.commit("gate.py", "old\n", "an old gate")
        old.must("push", "-q", "origin", "HEAD:main")
        hook = self.bare / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        with self.assertRaises(RuntimeError):
            install.install(self.clone())


class Order(unittest.TestCase):
    def test_a_probe_run_installs_first_and_a_broken_probe_cannot_undo_that(self):
        from proof import run
        calls = []
        with mock.patch.dict("os.environ", {"MACHINE": "0", "MODE": "probes"}), \
                mock.patch.object(run.install, "main", side_effect=lambda: calls.append("install")), \
                mock.patch.object(run.probes, "main", side_effect=lambda: calls.append("probes")):
            run.main()
        self.assertEqual(calls, ["install", "probes"])


if __name__ == "__main__":
    unittest.main()
