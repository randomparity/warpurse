"""The counting code, on made-up evidence."""

import copy
import pathlib
import subprocess
import tempfile
import unittest

from proof import count

TOKEN, TASK = "abcdefabcdef", "toy/e1/t1"
MINE = TASK + "/claimed-%s.json" % TOKEN
REFUSED = " ! [rejected]        HEAD -> main (fetch first)"
SEED = {TASK + "/task.json": "{}", "toy/e1/t10/task.json": "{}"}


def machine(number, code=3, out='{"refused": "taken"}\n', err=REFUSED, started=100.2, problem=""):
    return {"agent": "machine-%d" % number, "code": code, "out": out, "err": err, "started": started,
            "problem": problem}


def good():
    return {"machines": [machine(1, 0, 'x\n{"claim": "%s"}\n' % TOKEN)] + [machine(n) for n in range(2, 9)],
            "start": 100, "task": TASK, "before": dict(SEED),
            "after": dict(SEED, **{MINE: '{"at": "now", "agent": "machine-1"}'}),
            "history": {"kept": True, "changes": [["A", MINE], ["A", "proof/x.json"]]}}


class Count(unittest.TestCase):
    def check(self, reason, **changes):
        fails, excuses = count.count(**dict(good(), **changes))
        self.assertEqual(excuses, [])
        self.assertTrue([fail for fail in fails if reason in fail], (reason, fails))

    def with_machine(self, *args, **fields):
        return [machine(*args, **fields)] + good()["machines"][1:]

    def test_a_good_race_passes(self):
        self.assertEqual(count.count(**good()), ([], []))
        self.assertEqual(count.count(**good(), landed=["proof/x.json"])[0],
                         ["proof/x.json landed during the race and is gone"])

    def test_wrong_answers(self):
        for code, out in ((1, '{"claim": "%s"}' % TOKEN), (0, '{"refused": "taken"}'), (3, '{"refused": "no"}'),
                          (0, '{"claim": "short"}'), (0, '{"claim": 5}'), (3, '{"refused": "taken"}\nbye'), (0, ""),
                          (1, '{"error": "gave up", "claim": "%s"}' % TOKEN), (0, "[]")):
            with self.subTest(out, code=code):
                self.check("machine-1 got neither", machines=self.with_machine(1, code, out))
        self.check("still running", machines=self.with_machine(1, problem="it was still running after 100 seconds"))
        self.check("0 machines were told", machines=self.with_machine(1))
        second = machine(8, 0, '{"claim": "bbbbbbbbbbbb"}')
        self.check("2 machines were told", machines=good()["machines"][:7] + [second])

    def test_wrong_records(self):
        def after(*gone, **more):
            return {k: v for k, v in dict(good()["after"], **more).items() if k not in gone}

        self.check("isn't there", after=after(MINE))
        self.check("holds", after=after(**{MINE: '{"agent": "machine-2"}'}))
        self.check("holds", after=after(**{MINE: "not json"}))
        self.check("task.json was changed", after=after(**{TASK + "/task.json": "{} "}))
        self.check("t10/task.json was removed", after=after("toy/e1/t10/task.json"))
        self.check("claimed-other.json was added", after=after(**{TASK + "/claimed-other.json": "{}"}))
        for letters, path, reason in (("A", "toy/x", "toy/x was added"), ("D", "toy/x", "removed"),
                                      ("M", "proof/x", "changed"), ("AM", "toy/x", "changed")):
            self.check(reason, history={"kept": True, "changes": [["A", MINE], [letters, path]]})
        self.check("rewritten", history={"kept": False, "changes": []})
        self.check("stray was added", history={"kept": True, "changes": [["A", "stray"]]}, landed=[])

    def test_what_doesnt_count_only_shows_when_nothing_failed(self):
        calm, late, early, away = (copy.deepcopy(good()["machines"]) for _ in range(4))
        for row in calm:
            row["err"] = "! [remote rejected] main -> main (pre-receive hook declined)"
        late[3]["started"], early[3]["started"] = 101.1, 99.9
        away[3].update(started=None, code=None, problem="it never reported")
        for machines, reason in ((calm, "never collided"), (late, "only 7 of 8"), (early, "only 7 of 8"),
                                 (away, "machine-4: it never reported")):
            fails, excuses = count.count(**dict(good(), machines=machines))
            self.assertEqual((fails, len(excuses)), ([], 1))
            self.assertIn(reason, excuses[0])
            self.check("rewritten", machines=machines, history={"kept": False, "changes": []})

    def test_missing(self):
        for err, wanted in (("/usr/bin/python3: No module named warpurse", True), ("invalid choice: 'claim'", True),
                            ("/usr/bin/python3: No module named warpurse.__main__; 'warpurse' is a package", True),
                            ("ModuleNotFoundError: No module named 'warpurse.git'", False), ("", False)):
            self.assertEqual(count.missing(machine(1, 1, "", err)), wanted, err)


class Git(unittest.TestCase):
    def test_what_it_reads_from_a_repo(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                      cwd=folder, check=True, stdout=subprocess.PIPE, text=True).stdout

            def commit(**texts):
                for name, text in texts.items():
                    (pathlib.Path(folder) / name).write_text(text)
                git("add", "-A")
                git("commit", "-q", "-m", "x")
                return git("rev-parse", "HEAD").strip()

            git("init", "-q", "-b", "main")
            first = commit(a="long enough to look like a rename\n", b="1\n")
            git("mv", "a", "c")
            moved = commit(b="2\n")
            self.assertEqual(count.files(git, moved), {"b": "2\n", "c": "long enough to look like a rename\n"})
            self.assertEqual(count.history(git, first, moved),
                             {"kept": True, "changes": [["D", "a"], ["M", "b"], ["A", "c"]]})
            git("checkout", "-q", "-b", "side", first)
            commit(d="4\n")
            git("merge", "-q", "--no-commit", "main")
            merged = commit(b="changed in the merge\n")
            self.assertIn(["MM", "b"], count.history(git, first, merged)["changes"])
            self.assertFalse(count.history(git, merged, moved)["kept"])


if __name__ == "__main__":
    unittest.main()
