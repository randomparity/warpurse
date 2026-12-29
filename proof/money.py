"""Plays epic 8's run on GitHub, twelve machines with one budget, and prints what happened. The seven steps are in
specs/epic-8/plan.md.

It gives no verdict: a judge counts from the log. Each fact is one line that starts with >> and holds JSON, with
GitHub's time. Machine 0 leads, plays the second epic and prints the records. Machines 1 to 12 each claim a task.
Whoever gets one starts the real Claude Code, with a stand-in for the model.
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import traceback

from proof import checks, count, install
from proof.checks import ROOT, sleep_until
from proof.github import SECRETS, clean, say
from proof.hour import note, states
from proof.model import KEY, Model
from proof.probes import wait_for

CLOCK = None  # the address of another clock than GitHub's. Only a rehearsal has one
MACHINES = range(1, 13)
VERSION = "2.1.358"
INSTALL = ("npm", "install", "--no-audit", "--no-fund", "--registry", "https://registry.npmjs.org",
           "@anthropic-ai/claude-code@" + VERSION)
AGENT = "claude", "-p", "Do the next step until there are no more.", "--model", "sonnet", "--allowedTools", "Bash"
SILENT = "silentsilent"  # the token of the silent claim in the second epic
BUDGETS = {"e1": 500, "e2": 250}
AMOUNT = 100
PARTS = "early", "early", "endless", "agent dies", "both die"  # what the machines that get a task do, in their order
MODELS = {"early": {"done": 3}, "endless": {}, "agent dies": {"silent": 2}, "both die": {"silent": 2}}
READY, PATIENCE = 600, 300  # seconds for the machines to get ready, and for one part to be over


def get_claude(folder):
    """Install Claude Code, and return the folder with the program."""
    subprocess.run([*INSTALL, "--prefix", str(folder)], check=True, stdin=subprocess.DEVNULL, timeout=READY,
                   env={k: v for k, v in os.environ.items() if k not in SECRETS})
    return folder / "node_modules" / ".bin"


def agents(folder):
    """Return the pid and command of every agent that a launcher started for a clone or work folder in this one."""
    listed = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,stat=,args="], capture_output=True, text=True).stdout
    rows = [line.split(None, 3) for line in listed.splitlines()]
    launchers = {row[0] for row in rows if len(row) > 3 and "run.py --records %s/" % folder in row[3]}
    return {int(row[0]): row[3] for row in rows if len(row) > 3 and row[1] in launchers and row[2][0] != "Z"
            and "--max-budget-usd" in row[3]}


def launcher(records, task, token, agent):
    """The whole command that starts the launcher."""
    project, epic, name = task.split("/")
    return [sys.executable, str(ROOT / "warpurse" / "run.py"), "--records", str(records), "--project", project,
            "--epic", epic, "--task", name, "--claim", token, "--", *agent]


def claim(step, agent, records, task):
    """Claim a task, and print and return the answer."""
    row = checks.command(agent, records, task)
    note("claimed", step=step, agent=agent, task=task, started=row["started"], code=row["code"],
         answer=row["out"].strip(), problem=row["problem"])
    return {"code": row["code"], "answer": count.json_object(row["out"])}


def evidence(git, before, after, project):
    """Print every commit since before, and every record of the toy project."""
    say("=== every commit on the records' main, from before the tasks (%s) to the end (%s) ===" % (before, after))
    say(git("log", "-c", "--no-renames", "--reverse", "--name-status", "--format=%n%H %P %cI %s",
            before + ".." + after))
    say("=== every record of the toy project ===")
    for path, text in count.files(git, after, project).items():
        say("%s %s" % (path, text))
    note("the end")


def play(m, part, programs, records, task, token):
    """Start the launcher for a claim, and do to it what this machine's part says."""
    home, work = m.folder / "home", m.folder / "work"
    home.mkdir()
    work.mkdir()
    command = launcher(records, task, token, AGENT)
    with Model(**MODELS[part]) as model:
        # Nothing else of this machine's environment, so that no real key or address can get through.
        env = {"PATH": "%s:%s" % (programs, os.environ["PATH"]), "HOME": str(home), "LANG": "C.UTF-8",
               "ANTHROPIC_BASE_URL": model.address, "ANTHROPIC_API_KEY": KEY,
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        if CLOCK:
            env["WARPURSE_CLOCK"] = CLOCK

        def told(word):
            return (m.folder / word).read_text()

        def start(out, err):
            return subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True)

        with open(m.folder / "out", "w") as out, open(m.folder / "err", "w") as err:
            child = start(out, err)
        note("started the launcher", part=part, task=task, command=command, environment=env)
        pids = {"launcher": child.pid}
        try:
            wait_for(lambda: child.poll() is not None or agents(m.folder), PATIENCE, 0.1)
            for pid, words in agents(m.folder).items():
                pids["agent"] = pid
                note("the agent runs", task=task, command=words, processes=states(pids))
            if "die" in part and wait_for(lambda: child.poll() is not None or model.asked > 2, PATIENCE, 0.1) \
                    and child.poll() is None:
                who = ("launcher", "agent") if part == "both die" else ("agent",)
                for name in who:
                    os.kill(pids[name], signal.SIGKILL)
                time.sleep(1)
                child.poll()
                note("killed", task=task, who=who, processes=states(pids))
            wait_for(lambda: child.poll() is not None, PATIENCE, 0.1)
            note("ended", part=part, task=task, code=child.poll(), stdout=told("out"), stderr=told("err"),
                 processes=states(pids), requests=model.asked)
            if part == "both die":
                with open(m.folder / "out2", "w") as out, open(m.folder / "err2", "w") as err:
                    again, seen = start(out, err), {}
                    pids["second launcher"] = again.pid
                    wait_for(lambda: seen.update(agents(m.folder)) or again.poll() is not None, PATIENCE, 0.1)
                note("started the launcher again", task=task, command=command, code=again.poll(), stdout=told("out2"),
                     stderr=told("err2"), agents=list(seen.values()), requests=model.asked)
        finally:  # nothing of this is evidence, so it comes after the last note
            for pid in {*pids.values(), *agents(m.folder)}:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        note("the stand-in for the model", requests=model.asked, keys=sorted(map(str, model.keys)))


def work(m, number):
    """The part of a machine that claims a task. Return whether it could do it."""
    clone, programs = m.clone(), get_claude(m.folder / "claude")
    told = subprocess.run([str(programs / "claude"), "--version"], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "HOME": str(m.folder)}).stdout.strip()
    if not told.startswith(VERSION):
        raise RuntimeError("Claude Code %s isn't installed here: %r" % (VERSION, told))
    note("ready", claude=told)
    m.post("ready/" + m.name, {"claude": told})

    def word(name):
        """Wait for machine 0's word, or for its stop."""
        found = wait_for(lambda: (said := m.posted("word")).get(name) or said.get("stop"), 1200, checks.POLL)
        if not found or "why" in found:
            note("this machine stops here", why=found)
            return None
        return found

    if not (said := word("first")):
        return False
    task = "%s/e1/t%d" % (said["project"], number)
    clone.must("fetch", "-q", "origin")
    sleep_until(said["at"])
    row = claim(1, m.name, clone.path, task)
    sleep_until(said["at"] + checks.QUIET)
    m.post("first/" + m.name, row)
    if not (said := word("parts")):
        return False
    if part := said.get(m.name):
        play(m, part, programs, clone.path, task, row["answer"]["claim"])
        m.post("done/" + m.name, {"part": part})
        return True
    if not (said := word("second")):
        return False
    clone.must("fetch", "-q", "origin")
    sleep_until(said["at"])
    row = claim(6, m.name, clone.path, task)
    sleep_until(said["at"] + checks.QUIET)
    m.post("second/" + m.name, row)
    return True


def lead(m):
    """Machine 0's part: the budgets, the start times, the second epic, and every record and commit at the end."""
    project, answers = "m" + m.run, checks.QUIET + 2 * count.LIMIT
    note("versions", under_test=install.version(), claude=VERSION, clock=CLOCK, budgets=BUDGETS, amount=AMOUNT)

    def posted(kind, wanted, limit):
        wait_for(lambda: len(m.posted(kind)) >= wanted, limit, checks.POLL)
        return m.posted(kind)

    def stop(why):
        m.post("word/stop", {"why": why})
        note("stopped", why=why)
        return False

    def play_on():
        """The seven steps. Return whether they could all be played."""
        moment = {"at": int(time.time()) + checks.LEAD + 1, "project": project}
        m.post("word/first", moment)
        note("step 1 starts", at=moment["at"])
        rows = posted("first", len(MACHINES), checks.LEAD + answers)
        won = sorted((name for name in rows if rows[name]["code"] == 0), key=lambda name: int(name.split("-")[1]))
        refused = [name for name in rows if rows[name]["answer"] == {"refused": "budget"}]
        if (len(won), len(refused)) != (len(PARTS), len(MACHINES) - len(PARTS)):
            return stop("the claims of step 1 ended in another way than planned, so the other steps can't be played")
        parts = dict(zip(won, PARTS))
        note("the parts", parts=parts)
        m.post("word/parts", parts)
        if len(done := posted("done", len(PARTS), 4 * PATIENCE)) < len(PARTS):
            return stop("only these machines played their part to the end: " + ", ".join(sorted(done)))
        moment = {"at": int(time.time()) + checks.LEAD + 1}
        m.post("word/second", moment)
        note("step 6 starts", at=moment["at"])
        everyone = len(posted("second", len(refused), checks.LEAD + answers)) == len(refused)
        note("step 6 is over", everyone_answered=everyone)
        clone = m.clone()
        for name in "t1", "t2":
            claim(7, "other", clone.path, "%s/e2/%s" % (project, name))
        return everyone

    if len(ready := posted("ready", len(MACHINES), READY)) < len(MACHINES):
        return stop("not every machine was ready, so this run doesn't count: " + ", ".join(sorted(ready)))
    before = m.sync()
    records = {"%s/%s/epic.json" % (project, epic): {"cents": cents} for epic, cents in BUDGETS.items()}
    tasks = ["e1/t%d" % number for number in MACHINES] + ["e2/t1", "e2/t2"]
    records.update({"%s/%s/task.json" % (project, task): {"cents": AMOUNT} for task in tasks})
    records["%s/e2/t1/claimed-%s.json" % (project, SILENT)] = {
        "at": checks.stamp(time.time() - 120 * 60), "agent": "silent", "cents": AMOUNT}
    m.add(records)
    try:
        return play_on()
    finally:
        evidence(m.records.must, before, m.sync(), project)


def main(number):
    """Return whether this machine did its part. That says nothing about the commands or the launcher."""
    os.environ.pop("WARPURSE_CLOCK", None)
    if CLOCK:
        os.environ["WARPURSE_CLOCK"] = CLOCK
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            m = checks.Machine(pathlib.Path(folder).resolve(), number)
            return work(m, number) if number else lead(m)
        except Exception:
            say(traceback.format_exc())
            return False
