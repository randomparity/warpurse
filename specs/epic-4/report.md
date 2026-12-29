# Epic 4 closing report: missed

The owner closed this epic on December 29, 2026. A judge who took no part in the work wrote this report. [result.json](result.json) lists leftovers and bugs.

The work is on `claude/project-thread-lvg07t` at [631e8c4](https://github.com/randomparity/warpurse/tree/631e8c4), not on main.

## What failed and what remains

No part of [the finish line](https://github.com/randomparity/warpurse/blob/631e8c4/specs/epic-4/plan.md) was reached. No race ran on GitHub, so nothing new is proven there. Judges approved the commands and the race program on one machine. Only the three races and the pull request were left.

Main still has five bugs that the branch fixes. The worst: with the Git setting `push.recurseSubmodules` at `only`, two agents can both be told that they have the same task.

## What was tried

All three tasks passed on the first try:

1. **Ignore unusual Git settings:** one change fixed those five bugs, and caused five new ones in rare setups.
2. **Put takeover in the race program:** done.
3. **Fix the five new bugs,** added by the owner: done, and it caused four more, rarer still.

The limit, raised once for task 3, then no longer covered the races, and the owner stopped.

## Likely cause

**Evidence**

- Tasks 1 and 3 took nearly two thirds of what the three tasks cost. The plan said that the finish line didn't need task 1, and added it because the charter fixes such bugs right away.
- Every task ran over: task 1 cost 1.25 times its estimate, task 2 1.7 times and task 3 1.4 times. Setup and coordination had no estimate.
- After tasks 1 and 2, the races still fitted the first limit, by estimate. The owner was offered them first, and chose the five fixes, as the charter says.
- All nine new bugs trace back to one design: the commands rebuild the settings of `origin` instead of letting Git use them.
- For this report, main's `git push` was given two options instead: `--no-follow-tags` and `--no-recurse-submodules`. They closed the worst bug and one other, and caused none of task 1's five. Three stay, and one of those can lose work.
- The same rule stood in epics 2 and 3, where bugs that judges found in new commands were filed and the work went on. Task 1's five had broken setups that worked before.

**Inference**

- The main fault is the plan's: a broad fix that the finish line didn't need came before the first race, so whatever it broke was paid for before any proof. "Right away" needn't mean first: epic 3's fix for lost work reached main on its own.
- The charter's rule comes second. It brought in both side tasks, and sets no limit on rounds, so each fix can call for another. Low estimates come third.

**What the missed epics share**

Epics 1, 3 and 4 never ran one race for their finish line. Epic 2, the one that was met, ran one right after its first task. Tests of the proof stopped epics 1 and 3, but nothing was refused here. Four epics are too few to call it a rule.

**Did the earlier lessons hold up?**

- **One check in a task, closed lists, defined answers, one situation added to a working counter:** yes. Every test was approved at once.
- **Re-plan when a task costs double:** never triggered. No task reached double, yet together they ran over by almost half.

## What not to repeat

1. Don't put work that the finish line doesn't need ahead of the first race.
2. Don't change how every command reaches GitHub when an option on one call will do.
3. Don't let fixes of fixes go on without a limit. Rarity alone is a poor limit: the worst new bug of each round was rare, but put a claim in another repo. A limit on rounds would be a charter change, so it's the owner's to make.

## What a smaller epic could be

The three races alone, on 631e8c4 unchanged, with nothing to build. A bug found on the way is filed, unless it fails a race. That needs the owner's exception for the four bugs task 3 caused.

**What could reach main separately**

- **The two push options:** yes, as a small fix with its own test and judge.
- **The approved commands:** they fit onto main, and their tests pass there on one machine. But takeover, `alive`, `finish` and reading GitHub's clock would arrive unproven on GitHub, with the four new bugs. Nothing calls `alive` yet, so an agent that works for over an hour could lose its task. They should race first.

Stopping remains the default.
