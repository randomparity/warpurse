# Warpurse epic 9: bug clean-up

Approved by the owner on December 30, 2026. This epic's own limits are kept out of this repo.

Known bugs are spread over the result files of six epics, 84 entries in all, and nobody can see at a glance which ones still matter. This epic gives every entry a mark, fixes the few that a real project would soon meet, and keeps the rest that matter in one place.

**Outcome:** Warpurse can be tried on a real project without a known bug that wastes its budget or loses an agent's task in ordinary use.

**Review date:** January 9, 2027.

## Finish line

1. **The launcher's two faults are fixed.** The new test in [tasks.md](tasks.md) fails on today's launcher and passes on the new one, and the thirteen test files of today pass unchanged.
2. **The real Claude Code agrees.** On one machine, Claude Code 2.1.358 is refused before any answer in four ways: not signed in, a wrong key, too many requests (429), and no credit. Each time 0 cents are written down. Refused after two paid answers, the cost of those two is written down. When an answer breaks off with an error halfway, nothing is written down and the whole amount stays charged. A stand-in plays the model, so nothing is charged.
3. **[Epic 8's run](../epic-8/plan.md#the-run-on-github) gives the same right answers again,** rehearsed on one machine with the new launcher, the real Claude Code and the stand-in.
4. **The same files on main.** `warpurse/run.py` on main is byte for byte the one that passed 1 to 3, and `warpurse/__main__.py` is byte for byte today's.
5. **One list.** Every kept bug is an open issue of this repo with the label `bug`, and there are fewer than 20. The README links to them. If issues can't be created, the list is a file `BUGS.md` instead.

## What gets fixed

| Bug | Why a real project would meet it | Fix |
| --- | --- | --- |
| **A refused run uses up its amount.** When the model turns Claude Code away before its first answer, nothing was spent, but the whole amount stays charged. New, found while planning | A machine that isn't signed in, or a plan whose usage limit is reached. Four such runs use up an epic of 20 dollars with 5 for each claim | The launcher writes down 0 cents, but only when Claude Code itself reports it: a cost of 0, no model and no tokens used, and no crash |
| **Signs of life come late after a nap.** The launcher's 15 minutes stand still while the machine sleeps. Epic 7's bug-4 | A laptop. After a nap the next sign can be up to 15 minutes late, and another agent can take the task meanwhile. Or it was taken during the nap, and the first agent works on for up to 15 minutes | The launcher also looks at the ordinary clock, and sends a sign right after the machine wakes |
| **A file in the agent's folder can keep the launcher from starting.** It happens with an empty entry in PYTHONPATH. Epic 7's bug-5 | `PYTHONPATH=$PYTHONPATH:...` leaves an empty entry when it wasn't set before | The README's commands start Python with `-I`. No code changes |

The README also gets a short part on what to do when a run goes wrong, and epic 3's spec gets one number right (epic 7's bug-8).

## Which proof is needed again

`warpurse/__main__.py` doesn't change, so the races and claims proven on GitHub in epics 6 to 8 still hold for the file on main. `warpurse/run.py` does change, in when it sends a sign and in which cost it writes down. Neither depends on several machines acting at once, so a rehearsal on one machine is enough, and no run on GitHub is repeated. But from then on, the launcher on main isn't the exact file that ran on GitHub.

That's also why bugs in `warpurse/__main__.py` stay on the list: any change there would need new races on GitHub.

## Steps

1. **Publish.** One commit to main adds this folder.
2. **Build.** One task, in [tasks.md](tasks.md): test, judge, change, another judge.
3. **Prove.** Finish line 2 and 3 on one machine. The second judge does it again.
4. **File the list.** One issue for each bug kept in [bugs.md](bugs.md).
5. **Pull request.** The launcher, its new test, the README and the one line in epic 3's spec. The owner merges it.
6. **Record.** After the merge the finish line is checked on main, and one commit adds the result file.

| What goes wrong | What follows |
| --- | --- |
| A test or change is refused | That try has failed. A new builder gets the second and last one |
| The second try fails | The epic closes as missed |
| The change causes bugs | One round of fixes. What's left is filed, unless it loses data, opens a security hole or breaks the finish line. Then the change is undone and the try has failed |
| Finish line 2 or 3 fails because of the launcher | The try has failed |
| It fails for another reason, for example because Claude Code can't be installed | One more time. Then the owner gets one question |
| Issues can't be created | The same list goes into a file `BUGS.md` in the pull request |
| The limits run out, or the review date passes | The epic closes as missed |

## Where bugs live from now on

- **One place:** this repo's issues with the label `bug`. An agent can file one from any machine, without a commit to main.
- **What an issue holds:** what happens, who would meet it, a way around it, and how to show it.
- **Confirmed or suspected:** a bug that nobody has shown gets the label `suspected` too, and doesn't count toward the 20.
- **When it's fixed,** the pull request closes it. A result file only names the numbers of the issues that its epic opened or closed.
- **The result files of epics 1 to 8** stay as they are. [bugs.md](bugs.md) says what became of each entry.

## What stays open

- The ten bugs on the list, in [bugs.md](bugs.md). The one with the worst harm: agents whose clones push to different addresses, such as forks, can both get one task. The README says so.
- **A mistyped option still uses up the amount.** Claude Code then ends without telling a cost, and by the charter a run without a record is charged in full. The README says how to free it.
- **A claim that ended early holds its task** for an hour after its last sign, also when it cost nothing.
- **A laptop that really sleeps.** The test moves a clock instead. If its network needs more than 90 seconds to come back, the first sign fails, and the next comes 15 minutes later. A closed laptop that wakes for a moment now and then may send signs and keep its task.
- **The usage limit of a subscription** wasn't tried. The proof uses a key and the answer 429.
- **Everything in the README's "What isn't covered".** Those are limits, not bugs, and none of them changes.
- **Gaps in tests.** The charter still files every gap that a judge finds, and 34 of the 84 entries were such gaps. If they pile up again, that line of the charter is worth a second look.

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **More than 20 bugs are waiting:** 24 faults could be shown again, so they count as confirmed. The charter then holds new epics, and this one brings the number down.
- **Bugs are dropped without a fix, and not the worst are fixed first.** The charter has maintenance fix every confirmed bug, worst harm first. The two with the worst harm need new races on GitHub, and stay on the list.
- **Task 2 has no test,** because it only files issues. A judge reads them first.
- **An epic of its own for maintenance:** there's no upkeep epic yet.
- **The builder writes the test,** and a judge checks it before the change is written.
- **No merge script yet:** the owner merges the one pull request.
- **Done by hand, and kept in a private document:** this epic's limits, its costs and the assigning of work. There's no constitution yet.
