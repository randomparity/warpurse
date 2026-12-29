"""Counts one race to the finish line in specs/epic-2/plan.md, or to the one in specs/epic-4/plan.md when the task had
a silent claim, from collected evidence alone.

It judges both the race on GitHub and the one in tests/test_claim_race.py.
"""

from __future__ import annotations

import calendar
import json
import re
import time

MACHINES = 8
LIMIT = 100  # seconds a machine's command may take
SILENCE = 60 * 60  # seconds without a sign of life before a claim may end


def missing(row):
    """True when there's no claim command at all. One that breaks on an import does exist."""
    return bool(row["code"] and re.search(r"(?m)^\S+: No module named warpurse(\.__main__;.*)?$|"
                                          r"invalid choice: '?claim\b", row["err"]))


def json_object(text):
    try:
        found = json.loads(text)
    except ValueError:
        found = None
    return found if isinstance(found, dict) else {}


def answer(row):
    """Return ("claim", token), ("taken", None) or ("neither", what it did instead)."""
    if row["problem"]:
        return "neither", row["problem"]
    last = (row["out"].strip().splitlines() or [""])[-1]
    found = json_object(last)
    token = str(found.get("claim"))
    if row["code"] == 0 and found == {"claim": token} and re.fullmatch("[a-z0-9]{12,}", token):
        return "claim", token
    if row["code"] == 3 and found == {"refused": "taken"}:
        return "taken", None
    return "neither", "exit code %s after printing %r" % (row["code"], last[-200:])


def turned_away(text):
    """True when git says that a push was refused as out of date."""
    return bool(re.search(r"\[(remote )?rejected\].*\((fetch first|non-fast-forward|stale info|cannot lock ref|"
                          r"failed to update ref|incorrect old value provided)", text))


def files(git, commit, *folders):
    """Every file of a commit, or of some folders in it. git runs one git command and returns what it printed."""
    names = git("ls-tree", "-r", "-z", "--name-only", commit, *folders).split("\0")
    return {name: git("show", "%s:%s" % (commit, name)) for name in names if name}


def history(git, before, after):
    """What each commit between two places of main did. A rename is a removal and an addition."""
    return {"kept": git("rev-list", "--count", after + ".." + before).strip() == "0",
            "changes": sum(commits(git, before, after), [])}


def commits(git, before, after):
    """The same changes, in a list for each commit."""
    log = git("-c", "core.quotePath=false", "log", "-c", "--no-renames", "--name-status", "--format=%x00",
              before + ".." + after)
    return [[line.split("\t") for line in commit.splitlines() if line] for commit in log.split("\0")[1:]]


def seconds(record):
    """Return a record's time as a number, or nothing if it can't be read."""
    try:
        return calendar.timegm(time.strptime(record.get("at"), "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def takeover(task, silent, winner, before, after, commits):
    """Return what's wrong with how the winner's claim took over from the silent one."""
    old, end, new = ("%s/%s-%s.json" % (task, *name) for name in (
        ("claimed", silent), ("ended", silent), ("claimed", winner)))
    if old not in before:
        return ["there was no silent claim %s to take over" % old]
    signs = [json_object(text) for path, text in before.items()
             if path == old or path.startswith("%s/alive-%s-" % (task, silent))]
    if None in map(seconds, signs):
        return ["the silent agent's signs of life have a time that can't be read"]
    last, fails = max(signs, key=seconds), []
    if not any(sorted(commit) == sorted([["A", end], ["A", new]]) for commit in commits):
        fails.append("no commit added %s and %s and nothing else" % (end, new))
    ended = json_object(after.get(end, ""))
    if (ended.get("by"), ended.get("silent_since")) != (winner, last["at"]):
        fails.append("%s doesn't name %s and the last sign of life, %s: %s" % (end, winner, last["at"], ended))
    for path in end, new:
        at = seconds(json_object(after.get(path, "")))
        if at is None or at - seconds(last) < SILENCE:
            fails.append("%s isn't dated 60 minutes or more after the last sign of life, %s" % (path, last["at"]))
    return fails


def count(machines, start, task, before, after, history, landed=None, silent=None, commits=()):
    """Return the reasons the race fails, and the reasons it doesn't count. With neither, it passes.

    machines: a row for each, with its agent, code, out, err, started (None if its command never ran) and problem
    task:     PROJECT/EPIC/TASK
    before, after: the files on main, by path. Only the toy project's are needed
    history:  what history() returns for the time between the two
    landed:   unrelated records that others added meanwhile, if it's known that nothing else may be there
    silent:   the token of the claim that has to end, if the race was for a silent agent's task
    commits:  what commits() returns for the time between the two. Only needed with silent
    """
    ran = [row for row in machines if row["started"] is not None]
    answers = [(row["agent"], *answer(row)) for row in ran]
    winners = {"%s/claimed-%s.json" % (task, token): agent for agent, kind, token in answers if kind == "claim"}
    told = sorted(agent for agent, kind, _ in answers if kind == "claim")
    claims = [path for path in after if path not in before and re.fullmatch(re.escape(task) + "/claimed-[^/]*", path)]

    fails = ["%s got neither the claim nor \"taken\": %s" % (agent, what)
             for agent, kind, what in answers if kind == "neither"]
    if len(told) != 1:
        fails.append("%d machines were told they have the task, not 1 (%s), %d were told it's taken, and it has "
                     "%d claim records" % (len(told), ", ".join(told) or "nobody",
                                           sum(kind == "taken" for _, kind, _ in answers), len(claims)))
    for path, agent in winners.items():
        if path not in after:
            fails.append("%s was told it has the task, but %s isn't there" % (agent, path))
        elif json_object(after[path]).get("agent") != agent:
            fails.append("%s was told it has the task, but %s holds %s" % (agent, path, after[path].strip()))

    ends = set()
    if silent:
        ends = {"%s/ended-%s.json" % (task, silent)}
        for token in [token for _, kind, token in answers if kind == "claim"]:
            fails += takeover(task, silent, token, before, after, commits)

    # The history shows what was undone later, and the files show what a rewritten history hides.
    happened = {({"A": "added", "D": "removed"}.get("".join(set(letters)), "changed"), path)
                for letters, path in history["changes"]}
    happened |= {("added", path) for path in after if path not in before}
    happened |= {("removed", path) for path in before if path not in after}
    happened |= {("changed", path) for path in before if after.get(path, before[path]) != before[path]}
    for what, path in sorted(happened):
        allowed = path in {*winners, *ends, *(landed or ())} or (
            landed is None and not path.startswith(task.split("/")[0] + "/"))
        if what != "added":
            fails.append("%s was %s" % (path, what))
        elif not allowed:
            fails.append("%s was added, and it isn't the record of a machine that was told it has the task" % path)
    fails += ["%s landed during the race and is gone" % path for path in landed or () if path not in after]
    if not history["kept"]:
        fails.append("the history of main was rewritten")
    if fails:
        return fails, []

    excuses, on_time = [], sum(0 <= row["started"] - start <= 1 for row in ran)
    if not any(turned_away(row["err"]) for row in ran):
        excuses.append("no push was turned away as out of date, so the machines never collided")
    if on_time < MACHINES:
        excuses.append("only %d of %d machines started the command within a second after the shared start%s" % (
            on_time, MACHINES, "".join("; %s: %s" % (row["agent"], row["problem"])
                                       for row in machines if row["started"] is None)))
    return [], excuses
