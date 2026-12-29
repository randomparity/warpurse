"""Runs epic 2's race, or epic 4's for a silent agent's task, on GitHub and prints its evidence. proof/count.py does
the counting.

Machine 0 leads and machines 1 to 8 race. The machines talk through the records repo with git, because the
workflow's token gets few API requests.
"""

from __future__ import annotations

import json
import os
import pathlib
import random
import signal
import subprocess
import sys
import tempfile
import time
import traceback

from proof import count, install
from proof.github import SECRETS, Clone, clean, say
from proof.probes import wait_for

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODES = ("check-1", "takeover")
SILENT = "silentsilent"  # the token of the claim that has to end in the mode takeover
LEAD = 60  # seconds from writing the start time to the start. At least 45, so that every machine sees it
QUIET = 60  # seconds after the start before a machine writes its answer. At least 45, so it can't collide with a claim
POLL = 5  # seconds between looks at the records repo


def stamp(moment=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def sleep_until(moment):
    while time.time() < moment:
        time.sleep(max(0, moment - time.time()))


def command(agent, clone, task):
    """Run the claim command without the keys, and print and return everything about it."""
    project, epic, name = task.split("/")
    args = ["claim", "--records", str(clone), "--project", project, "--epic", epic, "--task", name, "--agent", agent]
    row = {"agent": agent, "problem": "", "started": time.time()}
    child = subprocess.Popen([sys.executable, "-m", "warpurse", *args], cwd=ROOT,
                             env={k: v for k, v in os.environ.items() if k not in SECRETS},
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, errors="replace", start_new_session=True)
    try:
        out, err = child.communicate(timeout=count.LIMIT)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)  # with whatever it started, which would keep the pipes open
        out, err = child.communicate()
        row["problem"] = "it was still running after %s seconds" % count.LIMIT
    row.update(ended=time.time(), code=child.returncode, out=clean(out), err=clean(err))
    say("$ warpurse " + " ".join(args))
    show(row)
    return row


def absent(agent, problem):
    """The row of a machine whose command never ran, as far as anyone knows."""
    return {"agent": agent, "problem": problem, "started": None, "code": None, "out": "", "err": ""}


def show(row, start=None):
    began, ended = row["started"], row.get("ended")
    say("%s: %s%s, exit code %s %s\nstdout:\n%s\nstderr:\n%s" % (
        row["agent"], "never started the command" if began is None else "started the command at %s (%.3f)%s" % (
            stamp(began), began, "" if start is None else ", %.3f seconds after the shared start" % (began - start)),
        "" if ended is None else ", ended at %s (%.3f)" % (stamp(ended), ended),
        row["code"], row["problem"], row["out"], row["err"]))


class Machine:
    """One machine's clones and its view of the records."""

    def __init__(self, folder, number):
        self.folder, self.name, self.clones = pathlib.Path(folder), "machine-%d" % number, 0
        self.run = "%s-%s" % (os.environ["GITHUB_RUN_ID"], os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
        self.records = self.clone()

    def clone(self):
        """A new clone of the records. One lost connection shouldn't fail a run."""
        for left in (2, 1, 0):
            self.clones += 1
            try:
                return Clone(self.folder / ("clone%d" % self.clones), os.environ["GITHUB_REPOSITORY"] + "-claims",
                             key=os.environ["CLAIMS_KEY"], token=os.environ["GITHUB_TOKEN"])
            except (OSError, RuntimeError) as error:
                say("couldn't clone the records: %s" % error)
                if not left:
                    raise
                time.sleep(POLL)

    def sync(self):
        """Fetch the records, and return where main is."""
        for left in (2, 1, 0):
            code, text = self.records.run("fetch", "-q", "origin")
            if code == 0:
                self.records.must("reset", "-q", "--hard", "origin/main")
                return self.records.must("rev-parse", "HEAD")
            time.sleep(POLL)
        raise RuntimeError("can't read the records: " + text)

    def add(self, files):
        """Add records, however many other machines are adding theirs."""
        text = ""
        for _ in range(40):
            self.sync()
            for name, fields in files.items():
                path = self.records.path / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(fields) + "\n")
            self.records.must("add", "-A")
            if not self.records.must("status", "--porcelain"):
                return  # an earlier try did arrive
            self.records.must("commit", "-q", "-m", "proof: add " + min(files))
            code, text = self.records.run("push", "-q", "origin", "HEAD:refs/heads/main")
            if code == 0:
                return
            time.sleep(random.random() * POLL)
        raise RuntimeError("can't add to the records: " + text)

    def post(self, name, fields):
        """Leave a note for the other machines."""
        self.add({"proof/%s/%s.json" % (self.run, name): fields})

    def posted(self, kind):
        """Every note of a kind, by the rest of its name."""
        self.sync()
        return {f.stem: json.loads(f.read_text())
                for f in (self.records.path / "proof" / self.run / kind).glob("*.json")}


def race(m):
    """A racer's part: wait for the start time, claim once, and write the answer down later."""
    clone = m.clone()
    m.post("ready/" + m.name, {"at": stamp()})
    start = wait_for(lambda: m.posted("start").get("race"), 1200, POLL)
    if not start:
        raise RuntimeError("the race never got a start time")
    late = time.time() - start["at"]
    if late > 0:
        row = absent(m.name, "it came %.1f seconds late" % late)
        show(row)
    else:
        clone.must("fetch", "-q", "origin")
        sleep_until(start["at"])
        row = command(m.name, clone.path, start["task"])
    sleep_until(start["at"] + QUIET)
    m.post("answer/" + m.name, row)
    return True


def lead(m, silent=None):
    """Machine 0's part: the records, the start time, everyone's answers, and the evidence with the count. In a race for
    a silent agent's task, silent is the token of its claim."""
    project, names = "r%s-c1" % m.run, ["machine-%d" % n for n in range(1, count.MACHINES + 1)]
    task, claimed = project + "/e1/t1", [project + "/e1/t10", project + "/e10/t1", project + "-2/e1/t1"]
    if not wait_for(lambda: len(m.posted("ready")) >= count.MACHINES, 600, POLL):
        say("not every machine is ready, but the race starts anyway")
    records = {name + "/task.json": {} for name in (task, *claimed)}
    records.update({name + "/claimed-0123456789ab.json": {"at": stamp(), "agent": "earlier"} for name in claimed})
    if silent:
        records[task + "/claimed-%s.json" % silent] = {"at": stamp(time.time() - 120 * 60), "agent": "silent"}
        records[task + "/alive-%s-1.json" % silent] = {"at": stamp(time.time() - 61 * 60)}
    m.add(records)
    before, start = m.sync(), int(time.time()) + LEAD + 1
    m.post("start/race", {"at": start, "task": task})
    wait_for(lambda: len(m.posted("answer")) >= count.MACHINES, LEAD + QUIET + 2 * count.LIMIT, POLL)
    posted, after, git = m.posted("answer"), m.sync(), m.records.must
    rows = [posted.get(name) or absent(name, "it never reported") for name in names]

    say("=== every machine's answer. The shared start was %s (%d) ===" % (stamp(start), start))
    for row in rows:
        show(row, start)
    files = [count.files(git, commit, project) for commit in (before, after)]
    for title, found in zip(("before", "after"), files):
        say("=== every record of the toy project %s the race ===" % title)
        for path, text in found.items():
            say("%s %s" % (path, text))
    say("=== every commit on the records' main, from before the race (%s) to after it (%s) ===" % (before, after))
    say(git("log", "-c", "--no-renames", "--reverse", "--name-status", "--format=%n%H %P %cI %s", before + ".." + after))
    return verdict(rows, *count.count(rows, start, task, *files, count.history(git, before, after), silent=silent,
                                      commits=count.commits(git, before, after)))


def verdict(rows, fails, excuses):
    """The last block. Only a PASS is a success."""
    if any(map(count.missing, rows)):
        word, reasons = "MISSING", ["there's no claim command"]
    else:
        word, reasons = "FAIL" if fails else "DOESN'T COUNT" if excuses else "PASS", fails or excuses
    say("version under test: " + install.version())
    say("=== result ===\n%s%s" % (word, "".join("\n    " + reason for reason in reasons)))
    return word == "PASS"


def main(number, mode):
    """A racer's own result only says whether it did its part. Machine 0 has the verdict."""
    if number > count.MACHINES:
        say("%s has nothing for machine %d to do" % (mode, number))
        return True
    with tempfile.TemporaryDirectory() as folder:
        try:
            m = Machine(folder, number)
            return race(m) if number else lead(m, SILENT if mode == "takeover" else None)
        except Exception as error:
            say(traceback.format_exc())
            return False if number else verdict([], ["the race couldn't be finished: %s" % error], [])
