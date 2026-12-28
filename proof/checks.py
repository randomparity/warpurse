"""Runs the checks on GitHub and collects their evidence. proof/decide.py judges it.

Machine 0 leads, machines 1 to 12 race in checks 1 and 2, and machine 12 does check 3. Checks 4 to 8 are set
aside for the merge script's epic. Machine 0 does them, but only when a mode asks for one by its number.
The machines talk through the records repo with git, because the workflow's token gets few API requests.
"""

from __future__ import annotations

import json
import os
import pathlib
import random
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from proof import install
from proof.decide import OUTSIDERS, PAST, SPENT, USD, answer, decide, missing
from proof.github import SECRETS, Clone, api, clean, say
from proof.probes import wait_for

ROOT = pathlib.Path(__file__).resolve().parent.parent
RACES = {"1": 8, "2-epic-usd": 12, "2-project-usd": 12, "2-epic-minutes": 12, "2-project-minutes": 12}
MODES = dict({"checks": range(1, 4), "checks-60min": range(1, 4)}, **{"check-%d" % n: [n] for n in range(1, 9)})
LEAD = 60  # seconds from writing a start time to the start. At least 45, so that every machine sees it
QUIET = 60  # seconds after the start before a machine writes its answer. At least 45
POLL = 5  # seconds between looks at the records repo
GRACE = 15  # seconds past the silent limit before anyone acts on it
SILENT = {"checks-60min": 3600}  # check 3's limit, or two minutes
COMMAND_LIMIT, BATCH_LIMIT = 120, 900
RUN_LIMIT = 165 * 60  # GitHub stops a machine after 180 minutes, and machine 0 has to report before that


class Missing(Exception):
    """The command under test doesn't exist."""


def stamp(moment=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def sleep_until(moment):
    time.sleep(max(0, moment - time.time()))


def start_time():
    """A whole second far enough ahead."""
    return int(time.time()) + LEAD + 1


def command(name, *args, token=None, stage=None, limit=None):
    """Run one step from the outside, without the keys, and print and return everything it said."""
    env = {k: v for k, v in os.environ.items() if k not in SECRETS}
    env.update({"GITHUB_TOKEN": token} if token else {}, **({"WARPURSE_KILL_AT": stage} if stage else {}))
    child = subprocess.Popen([sys.executable, "-m", "warpurse", name, *map(str, args)], cwd=ROOT, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, errors="replace", start_new_session=True)
    row, limit = {"command": name}, limit or COMMAND_LIMIT
    try:
        out, err = child.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)  # with whatever it started, which would keep the pipes open
        out, err = child.communicate()
        row["problem"] = "it hung for %s seconds" % limit
    row.update(code=child.returncode, out=clean(out), err=clean(err))
    say("%s $ warpurse %s%s\nexit code: %s %s\nstdout:\n%s\nstderr:\n%s" % (
        stamp(), name, "".join(" %s" % a for a in args), row["code"], row.get("problem", ""), row["out"], row["err"]))
    return row


def ask(name, *args, **options):
    row = command(name, *args, **options)
    if missing(row):
        raise Missing(name)
    return row


def token_of(row):
    kind, value = answer(row)
    if kind != "done" or not re.fullmatch("[a-z0-9]+", str(value.get("claim"))):
        raise RuntimeError("the check needs a claim here, but got %s: %s" % (kind, value))
    return value["claim"]


def ground(project, tasks, usd=1000, minutes=1000, epic_usd=1000, epic_minutes=1000, silent=3600):
    """The toy records a check starts from. Each task is EPIC/TASK."""
    files = {"limits.json": {"usd": usd, "minutes": minutes, "silent_seconds": silent}}
    for task in tasks:
        files[task + "/task.json"] = {"usd": USD}
        files[task.split("/")[0] + "/epic.json"] = {"usd": epic_usd, "minutes": epic_minutes,
                                                    "review_on": stamp(time.time() + 30 * 86400)[:10]}
    return {project + "/" + name: fields for name, fields in files.items()}


class Machine:
    """One machine's clones and its view of the records."""

    def __init__(self, folder, number, mode):
        self.folder, self.number, self.mode, self.clones = pathlib.Path(folder), number, mode, 0
        self.repo, self.token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        self.run = "%s-%s" % (os.environ["GITHUB_RUN_ID"], os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
        self.silent = SILENT.get(mode, 120)
        self.records = self.claims_clone()

    def clone(self, repo, **access):
        """A new clone. One lost connection among the many a run makes shouldn't fail it."""
        for left in (2, 1, 0):
            self.clones += 1
            try:
                return Clone(self.folder / ("clone%d" % self.clones), repo, token=self.token, **access)
            except (OSError, RuntimeError) as error:
                say("couldn't clone %s: %s" % (repo, error))
                if not left:
                    raise
                time.sleep(POLL)

    def claims_clone(self):
        return self.clone(self.repo + "-claims", key=os.environ["CLAIMS_KEY"])

    def project(self, check):
        return "r%s-c%s" % (self.run, check)

    def sync(self):
        for left in (2, 1, 0):
            code, text = self.records.run("fetch", "-q", "origin")
            if code == 0:
                return self.records.must("reset", "-q", "--hard", "origin/main")
            time.sleep(POLL)
        raise RuntimeError("can't read the records: " + text)

    def read(self, folder):
        """Every record in a folder, by its path from there."""
        self.sync()
        top = self.records.path / folder
        return {str(f.relative_to(top)): json.loads(f.read_text()) for f in sorted(top.rglob("*.json"))}

    def changed(self, number):
        """This check's records that were changed, renamed or deleted after they were added, in merges too."""
        self.sync()
        return sorted(set(self.records.must(
            "log", "-m", "--diff-filter=MDRT", "--name-only", "--format=", "origin/main",
            "--", ":(glob)%s*/**" % self.project(number)).split("\n")) - {""})

    def add(self, files):
        """Add records, however many other machines are adding theirs."""
        text = ""
        for _ in range(40):
            self.sync()
            for name, fields in files.items():
                path = self.records.path / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(fields, indent=1) + "\n")
            self.records.must("add", "-A")
            if not self.records.must("status", "--porcelain"):
                return  # an earlier try did arrive
            self.records.must("commit", "-q", "-m", "proof: add " + min(files))
            code, text = self.records.run("push", "-q", "origin", "HEAD:refs/heads/main")
            if code == 0:
                return
            time.sleep(random.random() * POLL)
        raise RuntimeError("can't add to the records: " + text)

    def post(self, check, name, fields):
        self.add({"proof/%s/%s/%s.json" % (self.run, check, name): fields})

    def posted(self, check):
        return self.read("proof/%s/%s" % (self.run, check))

    def claim(self, clone, project, task, agent):
        epic, name = task.split("/")
        return ask("claim", "--records", clone.path, "--project", project, "--epic", epic,
                   "--task", name, "--agent", agent)


# Checks 1 and 2

def run_race(m, clone, name):
    """One racer's part: wait for the start time, claim once, and write the answer down later."""
    start = wait_for(lambda: m.posted(name).get("start.json"), 1200, POLL)
    if not start:
        raise RuntimeError("race %s never got a start time" % name)
    late = time.time() - start["at"]
    if late > 0:
        row = {"problem": "machine %d came %.1f seconds late" % (m.number, late)}
        say(row["problem"])
    else:
        epic, task = start["tasks"][str(m.number)].split("/")
        clone.must("fetch", "-q", "origin")
        sleep_until(start["at"])
        row = command("claim", "--records", clone.path, "--project", start["project"], "--epic", epic,
                      "--task", task, "--agent", "machine-%d" % m.number)
    sleep_until(start["at"] + QUIET)
    m.post(name, m.number, row)


def lead_race(m, name, tasks, extra=None, **limits):
    """Machine 0's part: the records, the start time, and then everyone's answers."""
    project, machines = m.project(name), RACES[name]
    files = ground(project, tasks, **limits)
    files.update({project + "/" + path: fields for path, fields in (extra or {}).items()})
    m.add(files)
    m.post(name, "start", {"at": start_time(), "project": project,
                           "tasks": {str(n + 1): tasks[n % len(tasks)] for n in range(machines)}})

    def answers():
        rows = {path[:-5]: row for path, row in m.posted(name).items() if path != "start.json"}
        return rows if len(rows) == machines else None

    rows = wait_for(answers, LEAD + QUIET + 2 * COMMAND_LIMIT, POLL) or {
        path[:-5]: row for path, row in m.posted(name).items() if path != "start.json"}
    return {"rows": rows, "records": m.read(project)}


def past(first, second):
    """Two claims that are over: one was charged in full for its silence, the other spent less than it set aside."""
    task, claim = {"usd": USD}, {"at": stamp(), "agent": "past", "usd": USD, "try": 1}
    return {first + "/p1/task.json": task, second + "/p2/task.json": task,
            "%s/p1/claimed-%s.json" % (first, PAST[0]): claim, "%s/p2/claimed-%s.json" % (second, PAST[1]): claim,
            "%s/p1/ended-%s.json" % (first, PAST[0]): {"at": stamp(), "why": "silent", "usd": USD},
            "%s/p2/finished-%s.json" % (second, PAST[1]): {"at": stamp(), "usd": SPENT, "commit": "0" * 40, "pull": 1}}


def with_claims(*races):
    """Asked only after the last race, because the racers wait for every one."""
    if any(missing(row) for race in races for row in race["rows"].values()):
        raise Missing("claim")


def check_1(m):
    race = lead_race(m, "1", ["e1/t1"])
    with_claims(race)
    return race


def check_2(m):
    """Each limit leaves room for five claims, or none. The project's is used up across two epics."""
    one = ["e1/t%d" % n for n in range(1, 13)]
    two = ["e%d/t%d" % (1 + n % 2, n) for n in range(1, 13)]
    used, dollars = {"at": stamp(), "minutes": 60, "kind": "plan"}, 5 * USD + USD + SPENT
    grounds = {"2-epic-usd": (one, past("e1", "e1"), {"epic_usd": dollars}),
               "2-project-usd": (two, past("e1", "e2"), {"usd": dollars}),
               "2-epic-minutes": (one, {"e1/minutes-a.json": used}, {"epic_minutes": 60}),
               "2-project-minutes": (two, {"e1/minutes-a.json": dict(used, minutes=30),
                                           "e2/minutes-b.json": dict(used, minutes=30)}, {"minutes": 60})}
    races = {name[2:]: lead_race(m, name, tasks, extra, **limits)
             for name, (tasks, extra, limits) in grounds.items() if name in RACES}
    with_claims(*races.values())
    return races


# Check 3

def silence(m):
    """Machine 12's part. Two runs of one task go silent, one after the other, while another task's run keeps beating.

    It takes two and a quarter times the limit, which fits a machine's 180 minutes after the races.
    """
    project, clones = m.project("3"), [m.claims_clone() for _ in range(4)]
    m.add(ground(project, ["e1/t1", "e1/t2"], silent=m.silent))
    dead = token_of(m.claim(clones[0], project, "e1/t1", "dead"))
    alive = token_of(m.claim(clones[3], project, "e1/t2", "alive"))
    evidence, over = {"silent": m.silent, "dead": dead, "alive": alive}, threading.Event()

    def beat(clone, token):
        return ask("beat", "--records", clone.path, "--claim", token)

    def keep_beating():
        rows = []
        while not over.wait(m.silent / 4):
            rows.append(beat(clones[3], alive))
        return rows

    with ThreadPoolExecutor(3) as pool:
        beating = pool.submit(keep_beating)
        try:
            time.sleep(m.silent / 4)
            evidence["sign"] = beat(clones[0], dead)
            sign = time.time()
            sleep_until(sign + m.silent / 2)
            evidence["early"] = m.claim(clones[1], project, "e1/t1", "early")
            sleep_until(sign + m.silent + GRACE)
            evidence["waiting"] = list(pool.map(
                lambda n: m.claim(clones[n], project, "e1/t1", "waiting-%d" % n), (1, 2)))
            again = time.time()
            evidence["before"] = m.read(project)
            evidence["late_beat"] = beat(clones[0], dead)
            evidence["late_finish"] = ask("finish", "--records", clones[0].path, "--claim", dead, "--spent", "1.5",
                                          "--commit", "0" * 40, "--pull", "1")
            evidence["after"] = m.read(project)
            sleep_until(again + m.silent + GRACE)
            evidence["third"] = m.claim(clones[2], project, "e1/t1", "third")
            evidence["thief"] = m.claim(clones[1], project, "e1/t2", "thief")
        finally:
            over.set()
        evidence["beats"] = beating.result()
    return dict(evidence, records=m.read(project))


def run_silence(m):
    try:
        report = {"evidence": silence(m)}
    except Missing as error:
        report = {"missing": str(error)}
    except Exception:
        report = {"crash": clean(traceback.format_exc())}
    m.post("3", "report", report)


def check_3(m):
    left = m.began + RUN_LIMIT - time.time()
    report = wait_for(lambda: m.posted("3").get("report.json"), min(left, 3 * m.silent + 1200), 5 * POLL)
    if not report or "crash" in report:
        raise RuntimeError("machine 12 " + ("crashed: " + report["crash"] if report else "never reported"))
    if "missing" in report:
        raise Missing(report["missing"])
    return report["evidence"]


# Checks 4 to 8

class Leader(Machine):
    """Machine 0, with the toy repo's clones and what GitHub says about it."""

    def __init__(self, *args):
        super().__init__(*args)
        self.began = time.time()
        self.builder = self.clone(self.repo)
        self.keyed = self.clone(self.repo, key=os.environ["BATCH_KEY"])

    def get(self, path):
        for left in (2, 1, 0):
            try:
                status, found = api("GET", "repos/%s/%s" % (self.repo, path), self.token)
            except OSError as error:
                status, found = "no answer", error
            if status == 200:
                return found
            time.sleep(POLL)
        raise RuntimeError("GitHub answered %s for %s: %s" % (status, path, found))

    def test_runs(self, mark=0):
        """The tests workflow's runs after a mark, oldest first."""
        found = self.get("actions/workflows/tests.yml/runs?event=push&per_page=100")["workflow_runs"]
        return sorted((r for r in found if r["id"] > mark), key=lambda r: r["id"])

    def results(self, mark):
        """The job "all tests" is the answer. The run itself can be marked as changed later."""
        rows = []
        for run in self.test_runs(mark):
            jobs = self.get("actions/runs/%d/jobs" % run["id"])["jobs"]
            last = next((j for j in jobs if j["name"] == "all tests"), {})
            rows.append({"commit": run["head_sha"], "attempts": run["run_attempt"], "url": run["html_url"],
                         "conclusion": last.get("conclusion"), "finished": last.get("completed_at") or stamp()})
        return rows

    def moves(self, start):
        """Every move of main since it was at start, oldest first."""
        now, moves = self.builder.main(), []
        if now == start:
            return moves

        def listed():
            found = self.get("activity?ref=refs/heads/main&per_page=100")
            return found if found and found[0]["after"] == now else None

        for row in wait_for(listed, 120) or []:
            moves.insert(0, {"before": row["before"], "after": row["after"], "at": row["timestamp"]})
            if row["before"] == start:
                return moves
        raise RuntimeError("GitHub's activity list doesn't lead from %s to %s" % (start, now))


class Bench:
    """A toy project with a stand-in builder and judge."""

    def __init__(self, m, check, tasks):
        self.m, self.project, self.tool = m, m.project(check), m.claims_clone()
        m.add(ground(self.project, ["e1/" + task for task in tasks]))
        runs = m.test_runs()
        self.start, self.mark, self.changes = m.builder.main(), runs[-1]["id"] if runs else 0, []

    def record(self, name, fields):
        self.m.add({"%s/e1/%s.json" % (self.project, name): dict(fields, at=stamp())})

    def file(self, name):
        return "toy/numbers/%s-%s.txt" % (self.project, name)

    def push(self, name, base, path, text):
        """One commit on the change's own branch."""
        builder = self.m.builder
        builder.must("fetch", "-q", "origin")
        builder.must("checkout", "-q", "-B", name, base)
        commit = builder.commit(path, text, "test: toy change " + name)
        builder.must("push", "-q", "origin", "HEAD:refs/heads/toy/%s-%s" % (self.project, name))
        return commit

    def change(self, name, text="7\n", base="origin/main", path=None, ended=False, approved=True):
        """Claim a task, hand in a change with a pull request, and have it approved."""
        token = token_of(self.m.claim(self.tool, self.project, "e1/" + name, "builder"))
        commit = self.push(name, base, path or self.file(name), text)
        status, pull = api("POST", "repos/%s/pulls" % self.m.repo, self.m.token, {
            "title": "Toy change %s %s" % (self.project, name), "base": "main",
            "head": "toy/%s-%s" % (self.project, name), "body": "Made by a proof run."})
        if status != 201:
            raise RuntimeError("the toy pull request couldn't be opened: %s %s" % (status, pull))
        if ended:
            self.record("%s/ended-%s" % (name, token), {"why": "silent", "usd": USD})
        else:
            row = ask("finish", "--records", self.tool.path, "--claim", token, "--spent", "3.5",
                      "--commit", commit, "--pull", pull["number"])
            if answer(row)[0] != "done":
                raise RuntimeError("finish answered %s: %s" % answer(row))
        if approved:
            self.record("%s/approved-%s" % (name, commit), {"claim": token, "judge": "stand-in"})
        self.changes.append({"name": name, "token": token, "commits": [commit], "pull": pull["number"]})
        return commit

    def other(self, name, text):
        """A tested commit that somebody else is about to move main to."""
        keyed = self.m.keyed
        keyed.must("fetch", "-q", "origin")
        keyed.must("checkout", "-q", "-B", "other", "origin/main")
        commit = keyed.commit(self.file(name), text, "test: a tested commit from somebody else")
        keyed.must("push", "-q", "origin", "HEAD:refs/heads/batch/%s-other" % self.project)
        if not wait_for(lambda: any(r["head_sha"] == commit and r["conclusion"] == "success"
                                    for r in self.m.test_runs(self.mark)), 600):
            raise RuntimeError("the other commit never passed the tests")
        return commit

    def move_main(self, commit):
        self.m.keyed.must("push", "-q", "origin", commit + ":refs/heads/main")

    def batch(self, stage=None):
        """Every start gets new clones, as a machine that takes over from a dead one would have."""
        row = ask("batch", "--records", self.m.claims_clone().path,
                  "--repo", self.m.clone(self.m.repo, key=os.environ["BATCH_KEY"]).path,
                  "--github", self.m.repo, "--project", self.project,
                  token=self.m.token, stage=stage, limit=BATCH_LIMIT)
        if row.get("problem"):
            raise RuntimeError("batch: " + row["problem"])
        return row

    def evidence(self, **more):
        self.m.builder.must("fetch", "-q", "origin")
        commits = [c for change in self.changes for c in change["commits"]] + [more.get("other", self.start)]
        return dict(more, changes=self.changes, main=self.m.builder.main(), records=self.m.read(self.project),
                    in_main=[c for c in commits if self.m.builder.run(
                        "merge-base", "--is-ancestor", c, "origin/main")[0] == 0],
                    moves=self.m.moves(self.start), runs=self.m.results(self.mark))


def check_4(m):
    names = ["a", "b", "c", "d", "e"]
    bench = Bench(m, "4", names)
    for name in names:
        bench.change(name)
    row, pulls = bench.batch(), [change["pull"] for change in bench.changes]

    def merged():
        shown = [n for n in pulls if m.get("pulls/%d" % n)["merged"]]
        return shown if shown == pulls else None

    shown = wait_for(merged, 120) or [n for n in pulls if m.get("pulls/%d" % n)["merged"]]
    return bench.evidence(batch=row, merged_pulls=shown)


def check_5(m):
    bench = Bench(m, "5", ["a", "b", "c"])
    for name in ("a", "b", "c"):
        bench.change(name)
    other = bench.other("other", "8\n")
    approved = [change["commits"][0] for change in bench.changes]
    with ThreadPoolExecutor(1) as pool:
        batch = pool.submit(bench.batch)
        testing = wait_for(lambda: batch.done() or [r for r in m.test_runs(bench.mark) if r["head_sha"] != other
                                                    and r["status"] != "completed"], BATCH_LIMIT)
        if testing and not batch.done():
            bench.move_main(other)
        row = batch.result()
    return bench.evidence(batch=row, other=other, approved=approved)


def check_6(m):
    names = ["a", "b", "bad", "d", "e"]
    bench = Bench(m, "6", names)
    for name in names:
        bench.change(name, "a word\n" if name == "bad" else "7\n")
    row = bench.batch()
    retry = m.claim(bench.tool, bench.project, "e1/bad", "second builder")
    return bench.evidence(batch=row, retry=retry)


def check_7(m):
    bench = Bench(m, "7", ["good", *OUTSIDERS])
    bench.change("good")
    unapproved = bench.change("unapproved", approved=False)
    edited = bench.change("edited")
    bench.changes[-1]["commits"].append(bench.push("edited", edited, bench.file("edited"), "9\n"))
    bench.change("ended", ended=True)
    bench.change("carrier", base=unapproved)
    test = (ROOT / "scratch" / "files" / "toy" / "test_numbers.py").read_text()
    bench.change("locked", test + "\n# A change nobody may make.\n", path="toy/test_numbers.py")
    bench.move_main(bench.other("conflict", "8\n"))
    bench.change("conflict", base=bench.start)
    row = bench.batch()
    builder = m.builder
    builder.must("fetch", "-q", "origin")
    builder.must("checkout", "-q", "-B", "sneak", "origin/main")
    builder.commit(bench.file("sneak"), "7\n", "test: a push that must be refused")
    before = builder.main()
    code, text = builder.run("push", "origin", "HEAD:refs/heads/main")
    say(text)
    return bench.evidence(batch=row, push=[code, clean(text), before, builder.main()])


def check_8(m):
    evidence = {}
    for stage in ("before-tests", "during-tests", "after-tests", "between-halves", "after-main"):
        names = ["a", "bad", "c", "d"] if stage == "between-halves" else ["a", "b"]
        bench = Bench(m, "8-" + stage, names)
        for name in names:
            bench.change(name, "a word\n" if name == "bad" else "7\n")
        killed = bench.batch(stage)
        evidence[stage] = bench.evidence(killed=killed, batch=bench.batch())
    return evidence


CHECKS = {1: check_1, 2: check_2, 3: check_3, 4: check_4, 5: check_5, 6: check_6, 7: check_7, 8: check_8}


# The whole run

def judge(m, number):
    """Return the word for a check, and the reasons."""
    say("=== check %d ===" % number)
    try:
        evidence = dict(CHECKS[number](m), changed=m.changed(number))
        say("evidence: " + json.dumps(evidence))
        problems = decide(number, evidence)
        return ("FAIL", problems) if problems else ("PASS", [])
    except Missing as error:
        return "MISSING", ["there's no %s command" % error]
    except Exception as error:
        say(traceback.format_exc())
        return "FAIL", ["it couldn't be finished: %s" % error]


def show_evidence(m, start):
    """What a judge counts from, without trusting the verdicts."""
    say("=== the records of the toy projects ===")
    m.sync()
    mine = ":(glob)r%s-*/**" % m.run
    say(m.records.must("log", "--reverse", "--name-status", "--format=%n%H %cI %s", "origin/main", "--", mine))
    for name in m.records.must("ls-files", "--", mine).splitlines():
        say("%s %s" % (name, json.dumps(json.loads((m.records.path / name).read_text()))))
    say("=== every move of main, and the tests' result for it ===")
    for move in m.moves(start):
        runs = m.get("actions/workflows/tests.yml/runs?event=push&head_sha=" + move["after"])["workflow_runs"]
        say("%(at)s %(before)s -> %(after)s" % move + "".join(
            "\n  tests: %s %s" % (run["conclusion"], run["html_url"]) for run in runs or []) + (
            "" if runs else "\n  no tests ran on it"))


def summary(ran, verdicts):
    """The last block. Only a PASS for every check that was to run is a success."""
    say("=== result ===")
    for number in ran:
        word, reasons = verdicts.get(number, ("FAIL", ["it never reported"]))
        say("check %d: %s%s" % (number, word, "".join("\n    " + reason for reason in reasons)))
    return bool(ran) and all(verdicts.get(number, [""])[0] == "PASS" for number in ran)


def lead(folder, mode):
    start, verdicts, ran = install.main(), {}, MODES[mode]
    m = Leader(folder, 0, mode)
    racers = max([n for name, n in RACES.items() if int(name[0]) in ran], default=0)
    if racers and not wait_for(lambda: len(m.posted("ready")) >= racers, 600, POLL):
        say("not every machine is ready, but the races start anyway")
    for number in sorted(ran, key=lambda n: (n == 3, n)):  # check 3 waits on machine 12, so it's asked last
        verdicts[number] = judge(m, number)
    try:
        show_evidence(m, start)
    except Exception:
        say(traceback.format_exc())
        verdicts = {n: ("FAIL", ["the evidence couldn't be shown"] + why) for n, (_, why) in verdicts.items()}
    say("version under test: " + install.version())
    return summary(ran, verdicts)


def follow(folder, number, mode):
    """Machines 1 to 12. Their own result only says whether they did their part. Machine 0 has the verdict."""
    races = [name for name, n in RACES.items() if int(name[0]) in MODES[mode] and number <= n]
    waits = number == 12 and 3 in MODES[mode]
    if not races and not waits:
        say("this mode has nothing for machine %d to do" % number)
        return True
    m = Machine(folder, number, mode)
    if races:
        clone = m.claims_clone()
        m.post("ready", number, {"at": stamp()})
    done = True
    for name in races:
        try:
            run_race(m, clone, name)
        except Exception as error:  # the next race still needs this machine
            say(traceback.format_exc())
            done = False
            m.post(name, number, {"problem": clean("machine %d crashed: %s" % (number, error))})
    if waits:
        run_silence(m)
    return done


def main(number, mode):
    with tempfile.TemporaryDirectory() as folder:
        return follow(folder, number, mode) if number else lead(folder, mode)
