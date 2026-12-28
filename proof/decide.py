"""What each check decides, from collected evidence alone. The table is in specs/epic-1/task-2.md.

A decision returns a list of problems, and an empty list is a pass. Nothing here runs or fetches anything.
"""

from __future__ import annotations

import calendar
import json
import re
import time

from proof.probes import refused_by_rule

USD = 10  # what each toy task sets aside
SPENT = 4  # what the claim that was finished before a dollar race really spent
PAST = ("past1", "past2")  # the two claims that were over before a dollar race


def seconds(stamp):
    """A UTC time such as 2026-12-28T17:00:00Z, as a number."""
    return calendar.timegm(time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S"))


def missing(row):
    """True when the command under test doesn't exist. A command that breaks on an import does."""
    absent = r"\A\S+: No module named warpurse(\.__main__;.*)?$"
    unknown = r"invalid choice: '?%s\b" % re.escape(row.get("command", "?"))
    return bool(row.get("code") and (re.search(absent, row["err"], re.M) or re.search(unknown, row["err"])))


def answer(row):
    """Return ("done", object), ("refused", word) or ("broken", why)."""
    if row.get("problem"):
        return "broken", row["problem"]
    try:
        last = json.loads(row["out"].strip().splitlines()[-1])
    except (IndexError, ValueError):
        last = None
    if isinstance(last, dict):
        if row["code"] == 0 and "refused" not in last:
            return "done", last
        if row["code"] == 3 and isinstance(last.get("refused"), str):
            return "refused", last["refused"]
    return "broken", "exit code %s after printing %r" % (row["code"], row["out"][-200:])


def turned_away(text):
    """True when GitHub refused a push as out of date, which proves that two machines collided."""
    return bool(re.search(r"\[(remote )?rejected\].*\("
                          r"(fetch first|non-fast-forward|stale info|cannot lock ref|failed to update ref|"
                          r"incorrect old value provided)", text))


def kept(records, kind, token=None):
    """Every record of one kind as (what follows the kind in its name, fields), for one token or all."""
    named = [(re.fullmatch(r"(?:.*/)?%s-([^/]+)\.json" % kind, path), fields) for path, fields in records.items()]
    return [(m.group(1), fields) for m, fields in named if m and token in (None, m.group(1))]


def expect(row, kind, word, who):
    """One problem unless the command gave this answer."""
    got = answer(row)
    good = got[0] == kind and (word is None or got[1] == word)
    return [] if good else ["%s should have been %s, but was %s: %s" % (who, word or kind, *got)]


def race(evidence, machines, winners, word, past=()):
    """Who got in, who was refused with this word, and whether the machines really collided."""
    rows, records, problems = evidence["rows"], evidence["records"], []
    answers = [answer(rows[m]) for m in sorted(rows, key=int)]
    if len(rows) != machines:
        problems.append("%d of %d machines answered" % (len(rows), machines))
    problems += ["a machine's claim broke: " + value for kind, value in answers if kind == "broken"]
    claims = sorted(str(value.get("claim")) for kind, value in answers if kind == "done")
    files = dict(kept(records, "claimed"))
    if len(claims) != winners:
        problems.append("%d machines got a claim, not %d" % (len(claims), winners))
    if sorted(claims + list(past)) != sorted(files):
        problems.append("the machines hold %s, but the records say %s" % (claims, sorted(files)))
    problems += ["claim %s set aside %s dollars, not %s" % (token, fields["usd"], USD)
                 for token, fields in files.items() if fields["usd"] != USD]
    if answers.count(("refused", word)) != machines - winners:
        problems.append("%d machines were told %s, not %d" % (answers.count(("refused", word)), word,
                                                              machines - winners))
    if winners and not any(turned_away(row.get("err", "")) for row in rows.values()):
        problems.append("no push was turned away, so the machines never collided")
    return problems


def check_1(evidence):
    return race(evidence, 8, 1, "taken")


def check_2(evidence):
    problems = []
    for name in ("epic-usd", "project-usd", "epic-minutes", "project-minutes"):
        if name not in evidence:
            found = ["there was no such race"]
        elif name.endswith("usd"):
            found = race(evidence[name], 12, 5, "money", PAST)
        else:
            found = race(evidence[name], 12, 0, "minutes")
        problems += ["%s: %s" % (name, problem) for problem in found]
    return problems


def check_3(evidence):
    records, dead, alive = evidence["records"], evidence["dead"], evidence["alive"]
    claimed, ended = dict(kept(records, "claimed")), dict(kept(records, "ended"))

    def signs(token):
        return [seconds(claimed[token]["at"])] + [seconds(fields["at"]) for name, fields in kept(records, "beat")
                                                  if name.split("-")[0] == token]

    def over(token, who):
        """A silent claim is ended and charged in full, but not before the limit after its last sign of life."""
        if token not in ended:
            return ["the %s run's claim wasn't ended" % who]
        charged = ended[token]["usd"]
        found = [] if charged == USD else ["the %s run was charged %s, not the full amount" % (who, charged)]
        early = seconds(ended[token]["at"]) - max(signs(token)) < evidence["silent"]
        return found + (["the %s run's claim was ended early" % who] if early else [])

    def quiet(rows):
        """The records without the living run's beats, which go on all the time."""
        return {path: fields for path, fields in rows.items() if "/beat-%s-" % alive not in path}

    problems = [p for row in [evidence["sign"]] + evidence["beats"] for p in expect(row, "done", None, "a beat")]
    if len(signs(dead)) != 2:
        problems.append("the records hold %d beats of the silent run, not 1" % (len(signs(dead)) - 1))
    problems += expect(evidence["early"], "refused", "taken", "a claim before the limit") + over(dead, "silent")
    answers = [answer(row) for row in evidence["waiting"]]
    winners = [value.get("claim") for kind, value in answers if kind == "done"]
    if len(winners) != 1 or answers.count(("refused", "taken")) != 1:
        problems.append("of the two waiting builders, one should get the task: %s" % answers)
    elif claimed.get(winners[0], {}).get("try") != 2:
        problems.append("the new builder's claim isn't recorded as try 2")
    else:
        problems += over(winners[0], "second silent")
        if winners[0] in ended and seconds(ended[winners[0]]["at"]) - max(signs(alive)) >= evidence["silent"]:
            problems.append("the living run stopped beating before the last claim")
    problems += expect(evidence["late_beat"], "refused", "ended", "the dead run's beat")
    problems += expect(evidence["late_finish"], "refused", "ended", "the dead run's finish")
    if quiet(evidence["before"]) != quiet(evidence["after"]):
        problems.append("the dead run's late commands changed the records")
    problems += expect(evidence["third"], "refused", "tries", "a third claim")
    problems += expect(evidence["thief"], "refused", "taken", "a claim on the living run's task")
    return problems + (["the living run lost its claim"] if alive in ended else [])


def untested(evidence):
    """Every commit main moved to must have passed all tests before the move."""
    problems = []
    for move in evidence["moves"]:
        if not any(run["commit"] == move["after"] and run["conclusion"] == "success"
                   and seconds(run["finished"]) <= seconds(move["at"]) for run in evidence["runs"]):
            problems.append("main moved to %s before it had passed the tests" % move["after"])
    return problems


def landed(change, evidence):
    merged, problems = kept(evidence["records"], "merged", change["token"]), []
    if not set(change["commits"]) <= set(evidence["in_main"]):
        problems.append("%s isn't in main" % change["name"])
    if len(merged) != 1:
        problems.append("%s has %d merged records" % (change["name"], len(merged)))
    elif merged[0][1]["commit"] != change["commits"][-1]:
        problems.append("%s's merged record names another commit" % change["name"])
    return problems


def stayed_out(change, evidence, why=None, detail=""):
    """Not in main, not merged, and returned once for this reason, or never when there's no reason."""
    problems, back = [], kept(evidence["records"], "returned", change["token"])
    if set(change["commits"]) & set(evidence["in_main"]):
        problems.append("%s is in main" % change["name"])
    if kept(evidence["records"], "merged", change["token"]):
        problems.append("%s has a merged record" % change["name"])
    if [fields["why"] for _, fields in back] != ([why] if why else []):
        problems.append("%s has the wrong returned records: %s" % (change["name"], back))
    elif why and detail not in str(back[0][1].get("detail")):
        problems.append("%s's returned record doesn't name %s" % (change["name"], detail))
    return problems


def batch(evidence, bad=None):
    """What every finished batch owes: an answer, tested moves, the good in main and the bad out of it."""
    problems = expect(evidence["batch"], "done", None, "the batch") + untested(evidence)
    for change in evidence["changes"]:
        problems += (stayed_out(change, evidence, "failed", "test_numbers") if change["name"] == bad
                     else landed(change, evidence))
    return problems


def check_4(evidence):
    problems, runs = batch(evidence), evidence["runs"]
    if len(evidence["changes"]) != 5:
        problems.append("there were %d changes, not 5" % len(evidence["changes"]))
    if sum(run["attempts"] for run in runs) != 1:
        problems.append("the tests didn't run exactly once: %s" % runs)
    if evidence["main"] not in [run["commit"] for run in runs]:
        problems.append("main isn't the tested commit")
    if any(fields["main"] != evidence["main"] for _, fields in kept(evidence["records"], "merged")):
        problems.append("a merged record names another main")
    open_ones = [c["pull"] for c in evidence["changes"] if c["pull"] not in evidence["merged_pulls"]]
    return problems + ["pull request %s doesn't show as merged" % pull for pull in open_ones]


def check_5(evidence):
    problems, other = batch(evidence), evidence["other"]
    runs = [run for run in evidence["runs"] if run["commit"] != other]
    moved = [seconds(move["at"]) for move in evidence["moves"] if move["after"] == other]
    if not moved or not runs or moved[0] > seconds(runs[0]["finished"]):
        problems.append("main didn't move while the batch's tests ran")
    if other not in evidence["in_main"]:
        problems.append("the commit that moved main is lost")
    if len(runs) < 2 or runs[-1]["commit"] != evidence["main"]:
        problems.append("the batch wasn't tested again on the new main")
    if sorted(name for name, _ in kept(evidence["records"], "approved")) != sorted(evidence["approved"]):
        problems.append("the approvals changed")
    return problems


def check_6(evidence):
    problems = batch(evidence, "bad") + expect(evidence["retry"], "done", None, "a new claim on the bad change's task")
    token = answer(evidence["retry"])[1]
    tries = [fields["try"] for name, fields in kept(evidence["records"], "claimed")
             if isinstance(token, dict) and name == token.get("claim")]
    return problems + ([] if tries == [2] else ["the new claim isn't recorded as try 2: %s" % tries])


OUTSIDERS = ("unapproved", "edited", "ended", "carrier", "locked", "conflict")


def check_7(evidence):
    problems = expect(evidence["batch"], "done", None, "the batch") + untested(evidence)
    if {change["name"] for change in evidence["changes"]} != {"good", *OUTSIDERS}:
        problems.append("the changes were %s" % [change["name"] for change in evidence["changes"]])
    for change in evidence["changes"]:
        problems += (landed(change, evidence) if change["name"] == "good" else
                     stayed_out(change, evidence, "conflict" if change["name"] == "conflict" else None))
    if not refused_by_rule(*evidence["push"], "Cannot update this protected ref"):
        problems.append("the rule didn't refuse a builder's own push to main: %s" % evidence["push"][1])
    return problems


def check_8(evidence):
    problems = []
    for stage in ("before-tests", "during-tests", "after-tests", "between-halves", "after-main"):
        one = evidence[stage]
        found = batch(one, "bad")
        if one["killed"]["code"] != -9 or one["killed"].get("problem"):
            found.insert(0, "the first batch didn't kill itself: exit code %s" % one["killed"]["code"])
        problems += ["%s: %s" % (stage, problem) for problem in found]
    return problems


def decide(number, evidence):
    """The check's own decision, and what every check owes: a record is added once and stays as it is."""
    return DECIDE[number](evidence) + ["%s was changed after it was added" % name for name in evidence["changed"]]


DECIDE = {1: check_1, 2: check_2, 3: check_3, 4: check_4, 5: check_5, 6: check_6, 7: check_7, 8: check_8}
