# Task specs

The commands, their records and every answer they can give are defined in epic 3's [tasks.md](https://github.com/randomparity/warpurse/blob/8354872/specs/epic-3/tasks.md), under "The commands". Nothing there changes. That file comes to main with this epic.

Before either task starts, main is merged into the epic's branch. The commands there stay exactly as epic 3's judges approved them, because main's copy of the shared fix differs only in comments. Git reports a conflict in `warpurse/__main__.py` and `tests/test_claim_folder.py`. The branch's version wins in both, and the judge checks that `warpurse/` equals commit c11b981.

## Task 1: ignore Git settings that change what gets moved or pushed

**Delivers:** a change to how the three commands fetch and push, in the part they share. They reach GitHub with the settings of the clone's `origin`, but without the ones that make Git move or publish anything else: `fetch`, `push` and `mirror` of that origin, `push.followTags` and `push.recurseSubmodules`. Tried on one machine, it takes about 15 lines.

**The test** makes four clones. Each has an unpushed commit on local `main`, another branch checked out, an annotated tag, which GitHub doesn't have, on a commit that GitHub's `main` has, and a GitHub `main` that has moved on since. In each it runs `claim`, `alive` and `finish`, one after another.

| | The clone's setting | Today |
| --- | --- | --- |
| A | Its origin's fetch setting is `+refs/heads/*:refs/heads/*` | `claim` moves local `main` off the unpushed commit |
| B | The same without the `+` | `claim` gives up |
| C | `push.followTags` is on | `claim` pushes the tag |
| D | `push.recurseSubmodules` is `only` | `claim` says it has the task, but GitHub has no record. A second clone is told the same |

**Right answer,** after each command: it succeeds, GitHub has that command's one new record and nothing else new, and in the clone every branch, the current branch, the tag, the history that Git keeps of `main`'s moves, and the settings file are the same as before.

**Wrong versions it must catch:**

| | Wrong version | Clone |
| --- | --- | --- |
| 1 | Its fetch moves local `main`, in any one of the three commands | A |
| 2 | Its push moves local `main`, in any one of the three commands | A |
| 3 | It moves local `main` and puts it back | A |
| 4 | It gives up instead of claiming | B |
| 5 | It changes the clone's settings file, even if only for a moment that ends before the command does | A: the file's time of change is compared too |
| 6 | It pushes the tag, in any one of the three commands | C |
| 7 | It says it succeeded though its record isn't on GitHub, in any one of the three commands | D |

Every earlier test still passes, unchanged. Clone C fixes epic 3's known bug 3, a small one in the same file.

## Task 2: put takeover in the race program

**Delivers:** a new mode, `takeover`, in the race program on the epic's branch, and the counting for it. Nothing in `warpurse/` changes, and neither do the fixed files of the scratch repo. It also removes epic 3's refused race test from the branch.

- **The race** is epic 2's, with two more records on the task before it starts: a claim dated 2 hours earlier, and one sign of life dated 61 minutes earlier. Machine 0 leads, machines 1 to 8 race, and machines 9 to 12 have nothing to do.
- **The counter** is epic 2's, told which claim has to end. Everything it already checks stays. New: the record of the old claim's end is allowed, and has to be there, in one commit with the winner's claim and nothing else, with the right name and times.
- **The log** also shows when each machine's command ended.
- **The clock setting** for tests, `WARPURSE_CLOCK`, is never set by the scratch repo's workflow, so the race program doesn't take it out, as epic 3 planned. The judge checks that nothing in the tested version sets it.
- **Verdicts** are epic 2's: `PASS`, `FAIL`, `DOESN'T COUNT`, and `MISSING` when there's no command. A failure is decided first.
- **A machine that comes late** doesn't run its command. If all eight are late, nobody gets the task, and the run fails.
- **The mode `check-1`** gives the same verdicts as before.

**The test** runs the whole race on one machine, with the real commands, a local Git repo and a local clock. That has to be a `PASS`. The same evidence with each of the eight machines as the winner has to be a `PASS` too. Then it spoils the evidence in one way at a time, and compares only the verdict, not the reason's words.

**Wrong evidence it must catch:**

| | Wrong evidence | Verdict |
| --- | --- | --- |
| 1 | The old claim has no record of its end | `FAIL` |
| 2 | The end arrives one commit before the new claim | `FAIL` |
| 3 | The end arrives one commit after the new claim | `FAIL` |
| 4 | The end names another claim than the winner's | `FAIL` |
| 5 | The end gives the old claim's own time as the last sign of life | `FAIL` |
| 6 | The end, or the new claim, is dated 59 minutes after the last sign of life | `FAIL` |
| 7 | The new claim has no time | `FAIL` |
| 8 | The claim on the task `t10` has a record of its end too, in the same commit | `FAIL` |
| 9 | Machine 8 is told that it has the task too, and has its own claim record | `FAIL` |
| 10 | All eight are told `taken`, and nothing was added | `FAIL` |
| 11 | The old claim's record was removed | `FAIL` |
| 12 | The old sign of life was changed | `FAIL` |
| 13 | The task had no old claim, so it was a race for a free task | `FAIL` |
| 14 | One loser, tried for each of the seven, says `finished`, `ended`, `gave up` or `no such task` | `FAIL` |
| 15 | The winner says `taken`, `finished`, `ended`, `gave up` or `no such task`, though its claim is there | `FAIL` |
| 16 | GitHub turned away no push | `DOESN'T COUNT` |
| 17 | One machine started 1.5 seconds late | `DOESN'T COUNT` |
| 18 | Rows 1 and 16 together | `FAIL` |

Every earlier test still passes, unchanged, apart from the refused one.

## What closes these lists

A judge checks each test against its list and nothing more. Any other gap is filed as a bug. It holds the task only if it breaks the finish line, loses data or opens a security hole, as the charter says. For task 2, a gap in the counter doesn't break the finish line by itself, because a judge counts each race from the log.

## Final proof

No code changes. A race on GitHub is started, and again after each one ends, until three in a row pass on one version that the judge approved. A judge who built nothing counts each race from the machines' own logs.

**If a race fails because a command broke its spec,** that version is out. A fix to what task 1 changed is task 1's second try, and the row starts at zero. If task 1 has no try left, it closes as missed, and a new row starts with the commands as epic 3 left them. If the fault is in a command as epic 3 left it, the work stops and the owner gets one question.

**If the race program is at fault,** the fix is task 2's second try. The commands stay the same, and the row starts at zero. With no try left, task 2 and the epic close as missed.

**If a race fails though the commands and the program followed their spec,** for example because GitHub couldn't be reached or all eight machines came late, the same version may start one new row. If that happens again, the work stops and the owner gets one question.
