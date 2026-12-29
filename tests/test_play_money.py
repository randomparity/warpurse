"""Epic 8, task 3's one test: both runs are rehearsed on this machine. The specs are specs/epic-8/plan.md, "The run on
GitHub" and "The real agent", and specs/epic-8/tasks.md. It takes about 80 seconds.

A small program takes Claude Code's place. It asks the stand-in for the model as Claude Code does, runs what that tells
it to, and stops at its limit. With REHEARSE=real, the first run is rehearsed with the real Claude Code instead, which
is then installed as on GitHub.

MODE=money in proof/run.py plays the run on GitHub, and proof/real.py the one on the owner's machine. What the test
needs from them:

- money.main(number) plays one machine, and real.main() the owner's command. checks.command makes every claim.
- money.CLOCK, INSTALL and VERSION say whose clock counts, what installs Claude Code, and which one. get_claude(folder)
  installs it and returns the folder with the program.
- Each fact is one line of the log: ">> " and then JSON, with GitHub's time in "github". "what" names it:
  - "claimed", for every claim: "step" (1, 6 or 7), "task", "started" by the machine's own clock, "code" and "answer".
  - "started the launcher" and "started the launcher again": the "command".
  - "killed": the "processes", a text for the "launcher" and the "agent", with "gone" in it for one that ended.
  - "ended": the launcher's "code", "stdout" and "stderr". "started the launcher again" has them too, with "agents",
    the agents that it started.
- On GitHub the toy project's name starts with m, and its epics are e1 and e2. On the owner's machine it's toy/e1.
- Waits go by checks.LEAD and checks.POLL. An agent on GitHub has CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1.
- The owner's agent gets exactly these options, in this order: -p and the prompt, --model sonnet, --tools Write,
  --permission-mode acceptEdits, --strict-mcp-config.
- No line of a log has PASS or FAIL as a word, because a judge gives the verdict.
"""

import collections
import contextlib
import decimal
import io
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from proof import checks, hour, money, real, run
from tests.local_github import REPO, LocalGitHub
from tests.records import Clock

ROOT = pathlib.Path(checks.ROOT)
REAL = os.environ.get("REHEARSE") == "real"
KEYS = {"BATCH_KEY", "CLAIMS_KEY", "GITHUB_TOKEN"}
VERDICT = r"\b((?i:pass|passed|fail)|FAILED)\b"  # git itself may say "failed"
KILLED = "no cost, so the whole amount stays charged"
# Like Claude Code: it stops when its cost has reached the limit, and then ends with code 1. A token costs what it takes
# to make an answer of the stand-in cost 6.7 cents. Without a stand-in, on the owner's machine, an answer is 4 cents.
FAKE = """#!%s
import json, os, pathlib, subprocess, sys, urllib.request
folder = %r
if "--version" in sys.argv:
    pathlib.Path(folder, "version-%%d" %% os.getpid()).write_text(json.dumps(dict(os.environ)))
    sys.exit(print("2.1.358 (Claude Code)"))
with open(os.path.join(folder, "seen-%%d" %% os.getpid()), "w") as seen:
    json.dump({"env": dict(os.environ), "argv": sys.argv, "cwd": os.getcwd(), "home": os.listdir(os.environ["HOME"])},
              seen)
limit, cost, told = float(sys.argv[sys.argv.index("--max-budget-usd") + 1]), 0, None
while cost < limit and told != "end_turn":
    if address := os.environ.get("ANTHROPIC_BASE_URL"):
        with urllib.request.urlopen(urllib.request.Request(address + "/v1/messages", json.dumps({
                "model": "x", "tools": [{"name": "Bash"}], "messages": []}).encode(),
                {"X-Api-Key": os.environ["ANTHROPIC_API_KEY"]})) as answer:
            said = json.load(answer)
        told, cost = said["stop_reason"], cost + said["usage"]["output_tokens"] * 0.067 / 6500
        for block in said["content"]:
            if block["type"] == "tool_use":
                subprocess.run(block["input"]["command"], shell=True)
    else:
        cost += 0.0411
        pathlib.Path("story-%%s.txt" %% cost).write_text("Once")
over = cost >= limit
print(json.dumps({"type": "result", "subtype": "error_max_budget_usd" if over else "success", "session_id": "s1",
                  "total_cost_usd": cost}))
sys.exit(over)
"""


def processes(folder):
    """Every launcher and agent of this rehearsal that runs, as ps tells it."""
    ps = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,stat=,args="], capture_output=True, text=True).stdout
    rows = [line.split(None, 3) for line in ps.splitlines()]
    # Another rehearsal's agents don't count, but the real Claude Code doesn't show its folder.
    agent = r"(\S+ )?%sclaude --max-budget-usd " % (r"(\S+/)?" if REAL else re.escape(folder) + "/programs/")
    return [row[3] for row in rows if len(row) > 3 and row[2][0] != "Z" and (
        "run.py --records %s/" % folder in row[3] or re.match(agent, row[3]))]


def facts(log):
    return [json.loads(line[3:]) for text in log for line in text.split("\n") if line.startswith(">> ")]


class Shared(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        self.folder = str(pathlib.Path(stack.enter_context(
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True))).resolve())
        self.clock = stack.enter_context(Clock())
        self.programs = pathlib.Path(self.folder) / "programs"
        self.programs.mkdir()
        (self.programs / "claude").write_text(FAKE % (sys.executable, self.folder))
        (self.programs / "claude").chmod(0o755)
        self.claims = []  # for each claim: when it began, when it ended, and what ran just before
        command = checks.command

        def watched(*args):
            before, began = processes(self.folder), time.time()
            row = command(*args)
            self.claims.append((began, time.time(), before))
            return row

        for patch in (mock.patch.object(tempfile, "tempdir", self.folder),
                      mock.patch.object(checks, "command", watched),
                      mock.patch.object(money, "CLOCK", self.clock.address)):
            stack.enter_context(patch)
        self.stack = stack

    def record(self, path):
        return json.loads(self.git("show", "main:" + path))

    def paths(self, start):
        return [path for path in self.git("ls-tree", "-r", "--name-only", "main").split() if path.startswith(start)]

    def whole(self, log, project):
        """The log has every record in full, and every commit with its files."""
        text = "\n".join(log)
        for path in self.paths(project + "/"):
            self.assertIn("%s %s" % (path, self.git("show", "main:" + path)), text)
            self.assertIn("A\t" + path, text)
            for commit in self.git("log", "--format=%H", "main", "--", path).split():
                self.assertIn(commit, text)

    def told(self, found, log):
        """Each fact has GitHub's time, and there's no verdict."""
        for line in "\n".join(log).split("\n"):
            self.assertNotRegex(line, VERDICT)
        for fact in found:
            self.assertRegex(fact["github"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", fact)
            if fact["what"] in ("claimed", "ended", "started the launcher again"):
                self.assertIsInstance(fact["code"], int, fact)


class OnGitHub(Shared):
    def test_nothing_real_is_used(self):
        """What the mode would use on GitHub."""
        with mock.patch.object(money, "CLOCK", None), \
                mock.patch.dict("os.environ", WARPURSE_CLOCK="http://127.0.0.1:9/", MODE="money", MACHINE="1"), \
                mock.patch.object(checks, "Machine", side_effect=OSError("no records here")) as asked, \
                contextlib.redirect_stdout(None):
            self.assertEqual(run.main(), 1)
            self.assertTrue(asked.called)
            self.assertNotIn("WARPURSE_CLOCK", os.environ, "another clock than GitHub's could count")
        with mock.patch.dict("os.environ", BATCH_KEY="b", CLAIMS_KEY="c", GITHUB_TOKEN="t"), \
                mock.patch.object(subprocess, "run") as ran:
            money.get_claude(pathlib.Path(self.folder))
        words = ran.call_args.args[0]
        self.assertEqual((words[0], money.VERSION), ("npm", "2.1.358"))
        self.assertIn("@anthropic-ai/claude-code@2.1.358", words)
        self.assertIn("https://registry.npmjs.org", words)
        self.assertFalse(KEYS & set(ran.call_args.kwargs["env"]))

    def test_the_run_goes_as_planned(self):
        local, self.logs = LocalGitHub(self.folder), {number: [] for number in range(13)}
        self.git = local.git(local.bare(REPO + "-claims"))

        def say(text):
            self.logs[int(threading.current_thread().name)].append(text)

        # As on GitHub, the machines look every 5 seconds, so without a shared start they'd claim seconds apart.
        patches = [*local.patches(), mock.patch.multiple(checks, LEAD=12, POLL=5),
                   *(mock.patch.object(place, "say", say) for place in (checks, hour, money)),
                   # None of this may reach an agent.
                   mock.patch.dict("os.environ", ANTHROPIC_API_KEY="real", ANTHROPIC_AUTH_TOKEN="real",
                                   CLAUDE_CODE_OAUTH_TOKEN="real", ANTHROPIC_BASE_URL="https://real.example")]
        # Installed only once here, because twelve would take up 4 GB.
        programs = money.get_claude(pathlib.Path(self.folder) / "claude") if REAL else self.programs
        patches.append(mock.patch.object(money, "get_claude", lambda folder: programs))
        for patch in patches:
            self.stack.enter_context(patch)
        machines = [threading.Thread(target=money.main, args=(n,), name=str(n), daemon=True) for n in self.logs]
        for machine in machines:
            machine.start()
        for machine in machines:
            machine.join(400)
            self.assertFalse(machine.is_alive(), "machine %s never ended" % machine.name)
        if REAL:
            print("\n".join("[%d] %s" % (number, text) for number, log in self.logs.items() for text in log))
        self.facts = {number: facts(log) for number, log in self.logs.items()}
        self.all = [fact for found in self.facts.values() for fact in found]
        self.e1, self.e2 = ("%s/%s/" % (self.paths("m")[0].split("/")[0], epic) for epic in ("e1", "e2"))
        for check in (self.steps_1_and_6, self.steps_2_to_5, self.step_7, self.the_money, self.what_ran,
                      self.the_agents, self.the_log):
            with self.subTest(check.__name__):
                check()

    def some(self, what, **more):
        return [fact for fact in self.all if fact["what"] == what and more.items() <= fact.items()]

    def steps_1_and_6(self):
        """Who got a task, and that the machines claimed together."""
        for step, won, first in (1, 5, 0), (6, 1, 12):
            claims = self.some("claimed", step=step)
            codes = collections.Counter(fact["code"] for fact in claims)
            self.assertEqual(codes, {0: won, 3: 7 if step == 1 else 6}, claims)
            self.assertEqual({fact["answer"] for fact in claims if fact["code"]}, {'{"refused": "budget"}'})
            self.assertEqual(len({fact["task"] for fact in claims}), len(claims))
            made = sorted(self.claims)[first:first + len(claims)]
            starts = [began for began, _, _ in made]
            # On a very busy machine it took them 0.8 seconds.
            self.assertLess(starts[-1] - starts[0], 1.5, "they didn't claim at the same moment")
            self.assertTrue(any(began < ended for (_, ended, _), began in zip(made, starts[1:])),
                            "each waited for the answer of the one before")
            for said, was in zip(sorted(fact["started"] for fact in claims), starts):
                self.assertAlmostEqual(said, was, delta=1)
        lost = {fact["task"] for fact in self.some("claimed", step=1, code=3)}
        self.assertEqual({fact["task"] for fact in self.some("claimed", step=6)}, lost)

    def spent(self, fact):
        """The cents written down for the launcher's claim, or nothing."""
        words = fact["command"]
        token, task = words[words.index("--claim") + 1], words[words.index("--task") + 1]
        self.assertEqual(self.record(self.e1 + "%s/claimed-%s.json" % (task, token))["cents"], 100)
        path = self.e1 + "%s/spent-%s.json" % (task, token)
        return self.record(path)["cents"] if path in self.paths(self.e1) else None

    def steps_2_to_5(self):
        """What became of the five launchers, and of the one that was started again."""
        ends = collections.Counter()
        for found in self.facts.values():
            for start in (fact for fact in found if fact["what"] == "started the launcher"):
                end = next(fact for fact in found if fact["what"] == "ended")
                cents, killed = self.spent(start), [fact for fact in found if fact["what"] == "killed"]
                again = [fact for fact in found if fact["what"] == "started the launcher again"]
                if killed:
                    self.assertIsNone(cents)
                    self.assertEqual(end["stdout"], "")
                    state = killed[0]["processes"]
                    self.assertEqual(set(state), {"launcher", "agent"})
                    self.assertIn("gone", state["agent"])
                    if end["code"] == -9:
                        self.assertIn("gone", state["launcher"])
                    else:
                        self.assertEqual(json.loads(end["stderr"])["error"], KILLED)
                    self.assertEqual(len(again), end["code"] == -9)
                    for fact in again:
                        self.assertEqual((fact["code"], fact["stdout"], json.loads(fact["stderr"]), fact["agents"]),
                                         (3, "", {"refused": "started"}, []))
                        self.assertEqual(fact["command"], start["command"])
                    ends[end["code"]] += 1
                    continue
                self.assertEqual((again, end["stderr"]), ([], ""))
                result = json.loads(end["stdout"], parse_float=decimal.Decimal)
                self.assertEqual(cents, math.ceil(result["total_cost_usd"] * 100))
                ends[end["code"], result["subtype"]] += 1
                low, high = (20, 40) if end["code"] == 0 else (90, 120)
                self.assertTrue(low <= cents <= high, cents)
        self.assertEqual(ends, {(0, "success"): 2, (1, "error_max_budget_usd"): 1, 137: 1, -9: 1})

    def step_7(self):
        """The second epic: a takeover, and then no room."""
        claims = [(fact["task"].split("/")[-1], fact["code"]) for fact in self.some("claimed", step=7)]
        self.assertEqual(claims, [("t1", 0), ("t2", 3)])
        self.assertEqual(self.some("claimed", step=7)[1]["answer"], '{"refused": "budget"}')
        kinds = [path[len(self.e2):].split("-")[0] for path in self.paths(self.e2)]
        self.assertEqual(sorted(kinds), ["epic.json", "t1/claimed", "t1/claimed", "t1/ended", "t1/task.json",
                                         "t2/task.json"])
        end = self.record(next(path for path in self.paths(self.e2) if "/ended-" in path))
        old = min(self.record(path)["at"] for path in self.paths(self.e2) if "/claimed-" in path)
        self.assertEqual(end["silent_since"], old)
        silent = hour.commands.seconds(end["at"]) - hour.commands.seconds(old)
        self.assertTrue(115 * 60 < silent < 130 * 60, silent)

    def the_money(self):
        """The plan's budgets and amounts, and what was used of them."""
        for epic, budget, tasks in (self.e1, 500, 12), (self.e2, 250, 2):
            files, used = {path: self.record(path) for path in self.paths(epic)}, 0
            self.assertEqual(files[epic + "epic.json"], {"cents": budget})
            self.assertEqual([record for path, record in files.items() if path.endswith("/task.json")],
                             [{"cents": 100}] * tasks)
            for path, record in files.items():
                if "/claimed-" in path:
                    used += files.get(path.replace("/claimed-", "/spent-"), record)["cents"]
            self.assertLessEqual(used, budget)
        # The launcher that's started again shows a sign of life before it's refused.
        kinds = collections.Counter(path.split("/")[-1].split("-")[0] for path in self.paths(self.e1))
        self.assertEqual(kinds, {"epic.json": 1, "task.json": 12, "claimed": 6, "alive": 6, "started": 5, "spent": 3})

    def what_ran(self):
        """When step 6 began, no launcher and no agent was left, dead or alive."""
        self.assertEqual(len(self.claims), 21)
        for _, _, before in sorted(self.claims)[12:]:
            self.assertEqual(before, [])

    def the_agents(self):
        """Exactly five started, each with a made-up key, an empty home folder and an address on this machine."""
        if REAL:
            return
        seen = [json.loads(file.read_text()) for file in pathlib.Path(self.folder).glob("seen-*")]
        self.assertEqual(len(seen), 5)
        for one in seen:
            env = one["env"]
            self.assertEqual((env["ANTHROPIC_API_KEY"], one["home"]), ("made-up-key", []))
            self.assertRegex(env["ANTHROPIC_BASE_URL"], r"^http://127\.0\.0\.1:\d+$")
            self.assertEqual(env.get("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"), "1", "it may contact other addresses")
            self.assertLessEqual(set(env), {"PATH", "HOME", "LANG", "LC_CTYPE", "PWD", "SHLVL", "_",
                                            "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "WARPURSE_CLOCK",
                                            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"})
            self.assertNotEqual(env["HOME"], os.environ["HOME"])
        for file in pathlib.Path(self.folder).glob("version-*"):
            self.assertFalse(KEYS & set(json.loads(file.read_text())), "claude --version got a key")

    def the_log(self):
        self.told(self.all, [text for log in self.logs.values() for text in log])
        self.whole(self.logs[0], self.e1.split("/")[0])
        for number in range(1, 13):  # a refused machine has a second claim, and one with a task has a launcher
            names = [fact["what"] for fact in self.facts[number]]
            self.assertEqual(names.count("claimed") + names.count("started the launcher"), 2, names)
            self.assertEqual(names.count("ended"), names.count("started the launcher"))


class OnTheOwnersMachine(Shared):
    def play(self, version=None):
        """Run the owner's command as he does, and return its exit code and log."""
        if version:
            file = self.programs / "claude"
            file.write_text(file.read_text().replace("2.1.358", version))
        home = pathlib.Path(self.folder) / "home"
        home.mkdir()
        # His own Git settings may ask for a signature.
        (home / ".gitconfig").write_text("[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = false\n")
        env = {"PATH": "%s:%s" % (self.programs, os.environ["PATH"]), "HOME": str(home), "MARK": "his own",
               "WARPURSE_CLOCK": "http://127.0.0.1:9/"}
        hub, delete = [], tempfile.TemporaryDirectory.cleanup

        def keep(made):
            """Keep the records for the test."""
            if (pathlib.Path(made.name) / "hub.git").exists():
                hub.append(pathlib.Path(made.name).rename(pathlib.Path(self.folder) / "kept"))
            delete(made)

        with mock.patch.dict("os.environ", env, clear=True), contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.object(tempfile.TemporaryDirectory, "__exit__", lambda made, *_: keep(made)):
            code = real.main()
        if hub:
            self.git = LocalGitHub.git(hub[0] / "hub.git")
        return code, out.getvalue()

    def test_it_stops_at_its_limit(self):
        code, log = self.play()
        self.assertEqual(code, 0, log)
        found = facts([log])
        self.told(found, [log])
        self.whole([log], "toy")
        claims = [(fact["task"], fact["code"]) for fact in found if fact["what"] == "claimed"]
        self.assertEqual(claims, [("toy/e1/t1", 0), ("toy/e1/t2", 3)])
        self.assertIn('{"refused": "budget"}', [fact.get("answer") for fact in found])
        end = next(fact for fact in found if fact["what"] == "ended")
        result = json.loads(end["stdout"], parse_float=decimal.Decimal)
        self.assertEqual((end["code"], end["stderr"], result["subtype"]), (1, "", "error_max_budget_usd"))
        spent = [self.record(path)["cents"] for path in self.paths("toy/") if "/spent-" in path]
        self.assertEqual(spent, [math.ceil(result["total_cost_usd"] * 100)])
        for path in "epic.json", "t1/task.json", "t2/task.json":
            self.assertEqual(self.record("toy/e1/" + path), {"cents": 30})
        seen = [json.loads(file.read_text()) for file in pathlib.Path(self.folder).glob("seen-*")]
        self.assertEqual(len(seen), 1)
        words, env = seen[0]["argv"], seen[0]["env"]
        self.assertIn("500", words.pop(words.index("-p") + 1))
        # It may write files where it's started, and nothing else.
        self.assertEqual(words[1:], ["--max-budget-usd", "0.27", "--output-format", "json", "-p", "--model", "sonnet",
                                     "--tools", "Write", "--permission-mode", "acceptEdits", "--strict-mcp-config"])
        self.assertEqual(pathlib.Path(seen[0]["cwd"]).name, "stories")
        self.assertTrue(seen[0]["cwd"].startswith(self.folder + "/"), "it could write among the owner's files")
        self.assertEqual(env["MARK"], "his own")
        self.assertFalse({"ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL"} & set(env))
        self.assertEqual(len(list((pathlib.Path(self.folder) / "kept" / "stories").glob("story-*"))), 7)

    def test_an_old_one_isnt_started(self):
        code, _ = self.play("2.1.216")
        self.assertEqual((code, list(pathlib.Path(self.folder).glob("seen-*")), self.claims), (1, [], []))

    def test_his_own_clock_doesnt_count(self):
        """His environment names one, and money.CLOCK doesn't. So each claim has to ask GitHub."""
        clocks = []

        def claim(*_):
            clocks.append(os.environ.get("WARPURSE_CLOCK"))
            raise OSError("no claims here")

        with mock.patch.object(money, "CLOCK", None), mock.patch.object(checks, "command", claim), \
                mock.patch.object(hour.commands, "github_time", return_value="now"), contextlib.suppress(OSError):
            self.play()
        self.assertEqual(clocks, [None])


if __name__ == "__main__":
    unittest.main()
