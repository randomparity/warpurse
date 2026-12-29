# Epic 3 closing report: missed

The owner closed this epic on December 29, 2026. A judge who took no part in the work wrote this report. [result.json](result.json) lists leftovers and bugs.

The work is on `claude/project-thread-lvg07t`, not on main: the commands at [c11b981](https://github.com/randomparity/warpurse/tree/c11b981), the refused test at [8354872](https://github.com/randomparity/warpurse/blob/8354872/tests/test_race_ending.py).

## What failed and what remains

No part of [the finish line](https://github.com/randomparity/warpurse/blob/8354872/specs/epic-3/plan.md) was reached. No race ran on GitHub: its program was never built.

The commands exist: `claim` takes over a silent task, and `alive` and `finish` work. Judges approved them on one machine, not on GitHub. All that's proven there is that its machines can read GitHub's clock.

Main still has epic 2's bug 3, which can lose unpushed work. [78f2f13](https://github.com/randomparity/warpurse/commit/78f2f13) fixes it, except in clones with an unusual fetch setting.

## What was tried

Tasks 1 to 4 each passed on the first try. Task 5 was to put a twelve-machine race on GitHub. Its test was refused twice, before any code:

1. A success could pass where only a refusal is allowed.
2. A new builder fixed that. But a wrong failure from an agent that had lost its task could pass, which the first judge had missed.

## Likely cause

**Evidence**

- Row 7 of task 5's list was "an answer the finish line doesn't allow, or none". That's a whole class, and both refusals came from it.
- The second judge filed two more gaps in that row as bugs. The suggested repair leaves them open.
- Judges weren't equally strict. Tasks 3 and 4 passed though variants of listed wrong versions got through. Task 5 was refused though earlier tests already caught the wrong command.
- A judge was to count every race from the public log, so the program's verdict was never the only proof.

**Inference**

- The main fault is the planner's: an open-ended row, in a task with five situations, sixteen commands and a new counter. The judge who settled the list missed it.

**Did epic 1's rules hold up?**

- **Define every answer first:** yes. The commands had full tables, and their tasks passed at once.
- **One check in each task:** in name only. Task 5's check held five.
- **Agree the wrong versions first:** agreed, but row 7 left the list open.
- **Re-plan when a task costs double:** untested. Spending was only readable for several tasks together.

Both missed epics were stopped by a test of the proof, not by the product.

## What not to repeat

1. Don't put "any other answer" in a list of wrong versions. Name each machine and each wrong answer.
2. Don't build a counter for a whole finish line at once. Add one situation to a counter that works.

The evidence supports no new process step.

## What a smaller epic could be

Eight machines go for one silent task, three races in a row. One gets it, seven are told `taken`, and one commit holds the old claim's end and the new claim.

It would reuse the commands unchanged, and add the ended record to epic 2's race and counter, which already fails any answer but the claim or `taken`. The other situations would stay untested on GitHub.

Bug 3's fix can go ahead separately. Stopping remains the default.
