"""Plays epic 7's hour on GitHub, and prints what happened. The timetable is in specs/epic-7/plan.md.

It gives no verdict: a judge counts from the log. Each fact is one line that starts with >> and holds JSON, with
GitHub's time. Machine 0 plays the other agent and prints the records. Machines 1 to 12 each start a launcher.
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

from proof import checks, count, install, standin
from proof.checks import ROOT, sleep_until
from proof.github import SECRETS, clean, say
from proof.probes import wait_for
from warpurse import __main__ as commands
from warpurse import run as launcher

MINUTE = 60  # seconds. Only a rehearsal has shorter ones
CLOCK = None  # the address of another clock than GitHub's. Only a rehearsal has one
LAUNCHER = sys.executable, str(ROOT / "warpurse" / "run.py")
LEAD = 1.5  # minutes from writing the start time to the start
SIGNED, STRIKE, FIRST, SECOND, WAKE, FINISH, LAST = 4, 5, 50, 64, 70, 72, 75  # when things happen, in minutes
PATIENCE = 3  # minutes for a launcher to end once it should
WORKS, AGENT_DIES, BOTH_DIE, FROZEN = (1, 2, 3, 4), (5, 6), (7, 8), (9, 10, 11, 12)
MACHINES = (*WORKS, *AGENT_DIES, *BOTH_DIE, *FROZEN)
COMMIT = "c" * 40  # what the stand-ins say they finished with


def note(what, **facts):
    """Print one fact."""
    try:
        now = commands.github_time(time.monotonic() + commands.STEP)
    except commands.WentWrong as error:
        now = str(error)
    say(">> " + json.dumps({"github": now, "what": what, **facts}))


def states(pids):
    """What ps says about each process, by name: T is frozen, and S, D or R is there."""
    found = {}
    for who, pid in pids.items():
        text = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        found[who] = "%d %s" % (pid, "gone" if not text or text[0] == "Z" else text)
    return found


def strike(pids, what, *who):
    for name in who:
        os.kill(pids[name], what)
    time.sleep(1)


def work(m, number):
    """The part of a machine with an agent: claim a task, start the launcher, and do to it what the timetable says."""
    clone, folder = m.clone(), m.folder / "agent"
    folder.mkdir()
    m.post("ready/" + m.name, {"at": checks.stamp()})
    word = wait_for(lambda: m.posted("word").get("start") or m.posted("word").get("stop"), 1200, checks.POLL)
    if not word or "why" in word:
        note("this machine does nothing", why=word)
        return
    task = "%s/e1/t%d" % (word["project"], number)
    options = ["--records", str(clone.path), "--project", word["project"], "--epic", "e1", "--task", "t%d" % number]

    def at(minute):
        sleep_until(word["at"] + minute * MINUTE)

    at(0)
    row = checks.command(m.name, clone.path, task)
    note("claimed", task=task, code=row["code"], answer=row["out"].strip())
    options += ["--claim", json.loads(row["out"])["claim"]]
    finish = [sys.executable, str(ROOT / "warpurse" / "__main__.py"), "finish", *options, "--commit", COMMIT]
    agent = [sys.executable, standin.__file__, "agent", str(folder), *finish]
    with open(m.folder / "out", "w") as out, open(m.folder / "err", "w") as err:
        child = subprocess.Popen([*LAUNCHER, *options, "--", *agent], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                 env={k: v for k, v in os.environ.items() if k not in SECRETS}, start_new_session=True)
    pids = {"launcher": child.pid}
    try:
        note("started the launcher", task=task, command=clean(" ".join([*LAUNCHER, *options])))
        for who in "agent", "second":
            file = folder / (who + ".pid")
            if wait_for(file.exists, SIGNED * MINUTE, 0.2):
                pids[who] = int(file.read_text())
        note("the agent runs", task=task, processes=states(pids))

        def ended():
            """Wait for the launcher's end, and print all about it."""
            began = time.time()
            wait_for(lambda: child.poll() is not None, PATIENCE * MINUTE, 0.2)
            note("ended", task=task, code=child.poll(), seconds=round(time.time() - began, 1), processes=states(pids),
                 stdout=(m.folder / "out").read_text(), stderr=(m.folder / "err").read_text())

        def stay():
            """Keep the machine up until the other agent has had its turn, or its end would stop any stray signs."""
            at(WAKE)
            note("the machine is still up", task=task, processes=states(pids))

        at(STRIKE)
        if stop := m.posted("word").get("stop"):
            note("this machine stops here", why=stop["why"])
        elif number in AGENT_DIES:
            strike(pids, signal.SIGKILL, "agent")
            note("killed", task=task, who=["agent"])
            ended()
            stay()
        elif number in BOTH_DIE:
            strike(pids, signal.SIGKILL, "launcher", "agent")
            note("killed", task=task, who=["launcher", "agent"])
            ended()
            stay()
        elif number in FROZEN:
            strike(pids, signal.SIGSTOP, *pids)
            note("froze", task=task, processes=states(pids))
            at(WAKE)
            note("still frozen", task=task, processes=states(pids))
            strike(pids, signal.SIGCONT, *pids)
            note("woke", task=task)
            ended()
        else:
            at(FINISH)
            note("told the agent to finish", task=task, processes=states(pids))
            (folder / "finish").touch()
            ended()
    finally:  # nothing of this is evidence, so it comes after the last note
        for pid in pids.values():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def lead(m):
    """Machine 0's part: the tasks, the start time, the other agent, and every record and commit at the end."""
    project = "h" + m.run
    note("versions", under_test=install.version(), minute=MINUTE, launcher=LAUNCHER, clock=CLOCK,
         seconds_between_signs=launcher.EVERY, silent_after=commands.SILENT)
    if not wait_for(lambda: len(m.posted("ready")) >= len(MACHINES), 600, checks.POLL):
        m.post("word/stop", {"why": "not every machine was ready"})
        note("stopped: not every machine was ready, so this run doesn't count", ready=sorted(m.posted("ready")))
        return False
    before = m.sync()
    m.add({"%s/e1/t%d/task.json" % (project, number): {} for number in MACHINES})
    start = int(time.time() + LEAD * MINUTE) + 1
    m.post("word/start", {"at": start, "project": project})
    clone = m.clone()
    note("minute 0 is at %s by this machine's clock" % checks.stamp(start))

    sleep_until(start + SIGNED * MINUTE)
    m.sync()
    late = [number for number in MACHINES
            if not list((m.records.path / project / "e1" / ("t%d" % number)).glob("alive-*.json"))]
    note("looked for every first sign of life", missing=late)
    if late:
        m.post("word/stop", {"why": "a first sign of life was late"})
    for minute, numbers in () if late else ((FIRST, MACHINES), (SECOND, MACHINES), (LAST, WORKS)):
        sleep_until(start + minute * MINUTE)
        for number in numbers:
            row = checks.command("other", clone.path, "%s/e1/t%d" % (project, number))
            note("the other agent went for a task", round=minute, task="t%d" % number, code=row["code"],
                 answer=row["out"].strip())
    if late:
        note("stopped: a first sign of life was late, so this run doesn't count")

    after, git = m.sync(), m.records.must
    say("=== every commit on the records' main, from before the tasks (%s) to the end (%s) ===" % (before, after))
    say(git("log", "-c", "--no-renames", "--reverse", "--name-status", "--format=%n%H %P %cI %s",
            before + ".." + after))
    say("=== every record of the toy project ===")
    for path, text in count.files(git, after, project).items():
        say("%s %s" % (path, text))
    note("the end")
    return not late


def main(number):
    """Return whether this machine did its part. That says nothing about the launcher."""
    os.environ.pop("WARPURSE_CLOCK", None)
    if CLOCK:
        os.environ["WARPURSE_CLOCK"] = CLOCK
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            m = checks.Machine(folder, number)
            return work(m, number) is None if number else lead(m)
        except Exception:
            say(traceback.format_exc())
            return False
