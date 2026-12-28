"""Every rule in the spec's table, against made-up evidence: good evidence passes, and one spoiled fact doesn't."""

import copy
import json
import unittest

from proof.decide import answer, decide, missing, turned_away

AT = "2026-12-28T17:%02d:00Z"
LATE = "To github.com:x/y.git\n ! [rejected]        HEAD -> main (fetch first)\nerror: failed to push\n"
RULE = "remote: error: GH013: Repository rule violations found\nremote: - Cannot update this protected ref.\n"
GONE = object()


def row(code=0, err="", **said):
    return {"command": "x", "code": code, "out": "a line\n%s\n" % json.dumps(said), "err": err}


def refused(word, err=""):
    return row(3, err, refused=word)


def race(machines, winners, word, past=()):
    rows = {str(n): row(claim="w%d" % n) if n <= winners else refused(word, LATE if n == machines else "")
            for n in range(1, machines + 1)}
    if not winners:
        rows[str(machines)]["err"] = ""
    tokens = ["w%d" % n for n in range(1, winners + 1)] + list(past)
    return {"rows": rows, "records": {"e1/t%d/claimed-%s.json" % (n, token): {"usd": 10, "try": 1}
                                      for n, token in enumerate(tokens, 1)}}


def silence():
    return {"silent": 120, "dead": "d", "alive": "a", "sign": row(), "beats": [row(), row()],
            "early": refused("taken"), "waiting": [refused("taken"), row(claim="n")],
            "late_beat": refused("ended"), "late_finish": refused("ended"), "before": {"x.json": 1},
            "after": {"x.json": 1, "p/e1/t2/beat-a-2.json": 1}, "thief": refused("taken"), "third": refused("tries"),
            "records": {"e1/t1/claimed-d.json": {"at": AT % 0, "usd": 10, "try": 1},
                        "e1/t2/claimed-a.json": {"at": AT % 0, "usd": 10, "try": 1},
                        "e1/t1/beat-d-1.json": {"at": AT % 1}, "e1/t2/beat-a-1.json": {"at": AT % 1},
                        "e1/t1/ended-d.json": {"at": AT % 3, "usd": 10, "why": "silent"},
                        "e1/t1/claimed-n.json": {"at": AT % 3, "usd": 10, "try": 2},
                        "e1/t2/beat-a-2.json": {"at": AT % 4},
                        "e1/t1/ended-n.json": {"at": AT % 5, "usd": 10, "why": "silent"}}}


def batch(*names, back=(), **more):
    """A finished batch: one tests run at :02 and one move of main at :03, for changes named after their tokens."""
    changes = [{"name": n, "token": n, "commits": ["c-" + n], "pull": i} for i, n in enumerate(names)]
    good = [n for n in names if n not in back]
    records = {"e1/%s/merged-%s.json" % (n, n): {"commit": "c-" + n, "main": "m"} for n in good}
    records.update({"e1/%s/approved-c-%s.json" % (n, n): {} for n in names})
    records.update({"e1/%s/returned-%s.json" % (n, n): {"why": "failed", "detail": "toy/test_numbers.py"}
                    for n in back})
    return dict({"batch": row(landed=good), "changes": changes, "records": records, "main": "m",
                 "in_main": ["c-" + n for n in good], "moves": [{"after": "m", "at": AT % 3}],
                 "runs": [{"commit": "m", "conclusion": "success", "finished": AT % 2, "attempts": 1}]}, **more)


def moved():
    good = batch("a", "b", other="o", approved=["c-a", "c-b"])
    good["in_main"].append("o")
    good["moves"].insert(0, {"after": "o", "at": AT % 1})
    good["runs"] = [{"commit": "o", "conclusion": "success", "finished": AT % 0, "attempts": 1},
                    {"commit": "old", "conclusion": "success", "finished": AT % 2, "attempts": 1}] + good["runs"]
    return good


def second_try():
    good = batch("a", "b", "bad", "d", "e", back=["bad"], retry=row(claim="again"))
    good["records"]["e1/bad/claimed-again.json"] = {"try": 2}
    return good


def outsiders():
    names = ["unapproved", "edited", "ended", "carrier", "locked", "conflict"]
    good = batch("good", *names, back=names, push=[1, RULE, "m", "m"])
    for name in names[:-1]:
        del good["records"]["e1/%s/returned-%s.json" % (name, name)]
    good["records"]["e1/conflict/returned-conflict.json"] = {"why": "conflict"}
    good["changes"][2]["commits"].append("c-edited-later")
    return good


def deaths():
    killed = {"command": "batch", "code": -9, "out": "", "err": ""}
    return {stage: batch("a", *(["bad", "c", "d"] if stage == "between-halves" else ["b"]),
                         back=["bad"] if stage == "between-halves" else [], killed=killed)
            for stage in ("before-tests", "during-tests", "after-tests", "between-halves", "after-main")}


GOOD = {1: race(8, 1, "taken"),
        2: {"epic-usd": race(12, 5, "money", ("past1", "past2")),
            "project-usd": race(12, 5, "money", ("past1", "past2")),
            "epic-minutes": race(12, 0, "minutes"), "project-minutes": race(12, 0, "minutes")},
        3: silence(), 4: batch("a", "b", "c", "d", "e"), 5: moved(), 6: second_try(), 7: outsiders(), 8: deaths()}

# The check, words from the problem it must give, where to spoil the evidence, and what to put there.
SPOILED = [
    (1, "7 of 8 machines", ("rows", "3"), GONE),
    (1, "2 machines got a claim", ("rows", "3"), row(claim="w3")),
    (1, "0 machines got a claim", ("rows", "1"), refused("taken")),
    (1, "the records say", ("rows", "1"), row(claim="another")),
    (1, "the records say", ("records", "e1/t1/claimed-w9.json"), {"usd": 10}),
    (1, "6 machines were told taken", ("rows", "3"), refused("busy")),
    (1, "never collided", ("rows", "8", "err"), "ssh: connect to host github.com: timed out"),
    (1, "set aside 0 dollars", ("records", "e1/t1/claimed-w1.json", "usd"), 0),
    (1, "late", ("rows", "3"), {"problem": "machine 3 came 2 seconds late"}),
    (1, "broke", ("rows", "3", "code"), 1),
    (2, "epic-usd: 4 machines got a claim", ("epic-usd", "rows", "1"), refused("money")),
    (2, "project-usd: 6 machines got a claim", ("project-usd", "rows", "6"), row(claim="w6")),
    (2, "project-usd: 6 machines were told money", ("project-usd", "rows", "6"), refused("minutes")),
    (2, "epic-usd: claim w1 set aside 11", ("epic-usd", "records", "e1/t1/claimed-w1.json", "usd"), 11),
    (2, "project-usd: claim w1 set aside 0", ("project-usd", "records", "e1/t1/claimed-w1.json", "usd"), 0),
    (2, "epic-usd: the machines hold", ("epic-usd", "records", "e1/t6/claimed-past1.json"), GONE),
    (2, "epic-minutes: there was no such race", ("epic-minutes",), GONE),
    (2, "epic-usd: no push", ("epic-usd", "rows", "12", "err"), ""),
    (2, "project-usd: no push", ("project-usd", "rows", "12", "err"), ""),
    (2, "epic-minutes: 1 machines got", ("epic-minutes", "rows", "1"), row(claim="w1")),
    (2, "project-minutes: 11 machines were told minutes", ("project-minutes", "rows", "1"), refused("money")),
    (2, "project-minutes: the machines hold", ("project-minutes", "records", "e1/t1/claimed-w1.json"), {"usd": 10}),
    (3, "the silent run's claim wasn't ended", ("records", "e1/t1/ended-d.json"), GONE),
    (3, "the silent run was charged 4", ("records", "e1/t1/ended-d.json", "usd"), 4),
    (3, "the silent run's claim was ended early", ("records", "e1/t1/ended-d.json", "at"), AT % 2),
    (3, "0 beats of the silent run", ("records", "e1/t1/beat-d-1.json"), GONE),
    (3, "a beat", ("sign",), refused("ended")),
    (3, "before the limit", ("early",), row(claim="m")),
    (3, "second silent run's claim wasn't ended", ("records", "e1/t1/ended-n.json"), GONE),
    (3, "second silent run was charged 0", ("records", "e1/t1/ended-n.json", "usd"), 0),
    (3, "second silent run's claim was ended early", ("records", "e1/t1/ended-n.json", "at"), AT % 4),
    (3, "stopped beating", ("records", "e1/t2/beat-a-2.json"), GONE),
    (3, "dead run's beat should", ("late_beat",), row()),
    (3, "one should get the task", ("waiting", 0), row(claim="m")),
    (3, "one should get the task", ("waiting", 1), refused("taken")),
    (3, "one should get the task", ("waiting", 0), refused("busy")),
    (3, "try 2", ("records", "e1/t1/claimed-n.json", "try"), 1),
    (3, "dead run's finish should", ("late_finish",), row()),
    (3, "changed the records", ("after", "y.json"), 1),
    (3, "a beat", ("beats", 1), refused("ended")),
    (3, "living run lost", ("records", "e1/t2/ended-a.json"), {"at": AT % 3, "usd": 10}),
    (3, "living run's task", ("thief",), row(claim="t")),
    (3, "a third claim", ("third",), row(claim="t")),
    (3, "a third claim", ("third",), refused("taken")),
    (4, "the batch should", ("batch", "code"), 1),
    (4, "not 5", ("changes", 4), GONE),
    (4, "exactly once", ("runs", 0, "attempts"), 2),
    (4, "exactly once", ("runs", 1), {"commit": "z", "conclusion": "success", "finished": AT % 1, "attempts": 1}),
    (4, "isn't the tested commit", ("main",), "z"),
    (4, "before it had passed", ("runs", 0, "conclusion"), "failure"),
    (4, "c has 0 merged records", ("records", "e1/c/merged-c.json"), GONE),
    (4, "c has 2 merged records", ("records", "e2/c/merged-c.json"), {"commit": "c-c", "main": "m"}),
    (4, "names another commit", ("records", "e1/c/merged-c.json", "commit"), "z"),
    (4, "names another main", ("records", "e1/c/merged-c.json", "main"), "z"),
    (4, "c isn't in main", ("in_main", 2), GONE),
    (4, "pull request 2 doesn't show", ("merged_pulls", 2), GONE),
    (5, "is lost", ("in_main", 2), GONE),
    (5, "a isn't in main", ("in_main", 0), GONE),
    (5, "didn't move while", ("moves", 0, "at"), AT % 3),
    (5, "didn't move while", ("moves", 0), GONE),
    (5, "tested again", ("runs", 1), GONE),
    (5, "before it had passed", ("runs", 2, "finished"), AT % 4),
    (5, "approvals changed", ("records", "e1/a/approved-c-new.json"), {}),
    (6, "d isn't in main", ("in_main", 2), GONE),
    (6, "bad is in main", ("in_main", 4), "c-bad"),
    (6, "bad has a merged record", ("records", "e1/bad/merged-bad.json"), {"commit": "c-bad"}),
    (6, "wrong returned records", ("records", "e1/bad/returned-bad.json"), GONE),
    (6, "wrong returned records", ("records", "e2/bad/returned-bad.json"), {"why": "failed"}),
    (6, "wrong returned records", ("records", "e1/bad/returned-bad.json", "why"), "conflict"),
    (6, "doesn't name test_numbers", ("records", "e1/bad/returned-bad.json", "detail"), "it failed"),
    (6, "a new claim", ("retry",), refused("taken")),
    (6, "try 2", ("records", "e1/bad/claimed-again.json", "try"), 1),
    (7, "good isn't in main", ("in_main", 0), GONE),
    (7, "edited is in main", ("in_main", 1), "c-edited-later"),
    (7, "conflict has the wrong", ("records", "e1/conflict/returned-conflict.json"), GONE),
    (7, "conflict has the wrong", ("records", "e1/conflict/returned-conflict.json", "why"), "failed"),
    (7, "didn't refuse a builder", ("push", 1), "Permission denied (publickey)"),
    (7, "didn't refuse a builder", ("push", 3), "n"),
    (7, "the changes were", ("changes", 6), GONE),
] + [(7, name + " is in main", ("in_main", 1), "c-" + name)
     for name in ("unapproved", "edited", "ended", "carrier", "locked", "conflict")
] + [(7, name + " has a merged record", ("records", "e1/x/merged-%s.json" % name), {"commit": "c-" + name})
     for name in ("unapproved", "edited", "ended", "carrier", "locked", "conflict")
] + [(7, name + " has the wrong", ("records", "e1/x/returned-%s.json" % name), {"why": "failed"})
     for name in ("unapproved", "edited", "ended", "carrier", "locked")
] + [spoiled for stage in GOOD[8] for spoiled in (
    (8, stage + ": the first batch didn't kill", (stage, "killed", "code"), 0),
    (8, stage + ": the first batch didn't kill", (stage, "killed", "problem"), "it hung"),
    (8, stage + ": the batch should", (stage, "batch"), row(1)),
    (8, stage + ": a has 0 merged", (stage, "records", "e1/a/merged-a.json"), GONE),
    (8, stage + ": a has 2 merged", (stage, "records", "e2/a/merged-a.json"), {"commit": "c-a"}),
    (8, stage + ": main moved to m before", (stage, "runs", 0, "finished"), AT % 4),
    (8, stage + ": main moved to z before", (stage, "moves", 1), {"after": "z", "at": AT % 5}))
] + [(number, "x.json was changed", ("changed", 0), "p/x.json") for number in GOOD] + [
    (8, "bad has the wrong", ("between-halves", "records", "e1/bad/returned-bad.json"), GONE),
    (8, "bad has the wrong", ("between-halves", "records", "e2/bad/returned-bad.json"), {"why": "failed"}),
]
GOOD[4]["merged_pulls"] = [0, 1, 2, 3, 4]
for good in GOOD.values():
    good["changed"] = []


def spoil(evidence, where, value):
    evidence = copy.deepcopy(evidence)
    place = evidence
    for step in where[:-1]:
        place = place[step]
    if value is GONE:
        del place[where[-1]]
    elif isinstance(place, list) and where[-1] == len(place):
        place.append(value)
    else:
        place[where[-1]] = value
    return evidence


class Decisions(unittest.TestCase):
    def test_good_evidence_gives_no_problem(self):
        for number, evidence in GOOD.items():
            with self.subTest(number):
                self.assertEqual(decide(number, evidence), [])

    def test_every_spoiled_fact_gives_its_problem(self):
        for number, words, where, value in SPOILED:
            with self.subTest(check=number, words=words, where=where):
                problems = decide(number, spoil(GOOD[number], where, value))
                self.assertTrue([p for p in problems if words in p], problems)


class TurnedAway(unittest.TestCase):
    def test_only_an_out_of_date_push_counts(self):
        line = " ! [%s] HEAD -> main (%s)\n"
        for text in (LATE, line % ("rejected", "non-fast-forward"), "!\tHEAD:refs/heads/main\t[rejected] (fetch first)",
                     line % ("remote rejected", "cannot lock ref 'refs/heads/main': is at a but expected b"),
                     line % ("rejected", "stale info"), line % ("remote rejected", "failed to update ref"),
                     line % ("remote rejected", "incorrect old value provided")):
            self.assertTrue(turned_away(text), text)
        for text in ("", RULE + line % ("remote rejected", "push declined due to repository rule violations"),
                     "fatal: Could not read from remote repository.", "I will fetch first",
                     line % ("remote rejected", "pre-receive hook declined")):
            self.assertFalse(turned_away(text), text)


class Answers(unittest.TestCase):
    def test_what_counts_as_missing(self):
        for err, expected in (("/usr/bin/python3: No module named warpurse\n", True),
                              ("/usr/bin/python3: No module named warpurse.__main__; 'warpurse' is a package "
                               "and cannot be directly executed\n", True),
                              ("Traceback\nModuleNotFoundError: No module named 'warpurse.git'\n", False),
                              ("warpurse: error: argument command: invalid choice: 'x' (choose from 'beat')", True),
                              ("warpurse: error: argument --why: invalid choice: 'y' (choose from 'z')", False),
                              ("", False)):
            with self.subTest(err):
                self.assertEqual(missing(dict(row(1), err=err)), expected)

    def test_an_answer_is_the_last_line_with_the_right_exit_code(self):
        self.assertEqual(answer(row(claim="a")), ("done", {"claim": "a"}))
        self.assertEqual(answer(refused("money")), ("refused", "money"))
        for broken in (row(1, claim="a"), row(0, refused="money"), row(3, claim="a"), dict(row(), out=""),
                       dict(row(), out="{}\nbye"), dict(row(), out="[]"), dict(row(), problem="it hung")):
            self.assertEqual(answer(broken)[0], "broken")


if __name__ == "__main__":
    unittest.main()
