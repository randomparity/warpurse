# Epic 1 closing report: missed

The owner closed this epic on December 28, 2026. A judge who took no part in the work wrote this report. Amounts of money and time are left out here, because budgets and spending are private. [result.json](result.json) lists what's left over, for a later epic's plan to answer.

The code and specs are on the branch `claude/project-thread-lvg07t` at [983b5ea](https://github.com/randomparity/warpurse/tree/983b5ea), not on main. That includes [the plan](https://github.com/randomparity/warpurse/blob/983b5ea/specs/epic-1/plan.md) with the full finish line.

## What failed and what remains

All of the finish line failed, even after the owner cut it from eight checks to three. The claim step was never built, so no version passed checks 1 to 3 even once.

Task 1 is finished. Its nine probes gave the expected answers, though probe 6 was only a replay. The scratch repos, setup script and gate work. The record format and race harness ran on GitHub. Checks 1 to 3 are a starting point, not an approved test. Checks 4 to 8 were refused and never repaired.

## What was tried

Task 2 was to write the checks before any claim code. The first try covered all eight, and a judge refused it. A new builder's second try covered three and caught 11 wrong versions, but another judge found six that still passed. That was the last try the charter allows.

## Likely cause

**Evidence**

- One task held eight checks, the contract for every later task and five repairs from task 1. Everything else waited on it.
- The budget was a guess, and task 1 cost about twice the amount set aside for it. The planner still started all eight checks, and asked the owner about scope only after they were refused.
- The spec named the refusals `closed`, `clock` and `busy` without defining them. The first judge's recorded list missed that. No check included a `finish` that succeeds.
- The second judge changed check 2's amounts, which the first judge had prescribed.

**Inference**

- The main fault is the planner's: it specified tests for unbuilt behaviour, in too large a task.
- "Would catch wrong work" has no end point. Each new judge could find more, so two tries were unlikely to be enough. The gaps were real, but nobody had set which ones mattered.

## What not to repeat

1. Don't put more than one check in a task. Build its step before writing the next check.
2. Don't write a check until every command's success, refusals and retries are defined.
3. Agree the list of wrong versions before building. A re-check covers that list only. New findings are filed, unless they break the finish line.
4. When a task costs double its set-aside, re-plan before starting the next.

## What a smaller epic could be

Check 1 alone: eight machines, one task, one winner, with the claim command built in the same epic. Money and dead runs would be left out. Stopping remains the default.
