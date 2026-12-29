# Warpurse epic 4: takeover

Approved by the owner on December 28, 2026. Limits are kept out of this repo.

**Replaces:** [epic 3, claims that end](https://github.com/randomparity/warpurse/blob/main/specs/epic-3/report.md), which closed as missed.

**Outcome:** when an agent has been silent for 60 minutes, exactly one other agent gets its task.

**Review date:** January 8, 2027.

## Finish line

On GitHub, one unchanged version of the commands passes this race three times in a row, with nobody stepping in:

1. Eight machines claim one task in the same second. Another agent claimed it 2 hours earlier, and its last sign of life is at least 61 minutes old.
2. Exactly one machine is told that it has the task.
3. Every other machine that ran the command is told `taken`.
4. One commit adds the old claim's end and the new claim, and nothing else. The new claim holds the winner's name and the token it was told. The end names the new claim and the old agent's last sign of life.
5. Both new records are dated at least 60 minutes after that sign of life. Their time is no more than 5 seconds before the shared start or after the last machine's answer.
6. Nothing else in the toy project was added, changed or removed.

**A run that fails:** any of points 2 to 6 isn't true, or the log can't show it. This is decided first, whatever else happened, and the row starts again at zero.

**A run that doesn't count:** nothing above went wrong, but GitHub turned away no push as out of date, so the machines never collided, or fewer than eight started the command within one second after the shared start. It neither adds to the row nor breaks it. After three of those in total, the work stops and the owner gets one question.

**How the judge can tell:** the public log shows when each machine's command started and ended, its own output, every record of the toy project, and every commit on the records' `main` during the race. The judge counts from those, not from the program's own verdict. The program checks everything but the 5 seconds in point 5, which only the judge checks.

**Why nobody waits an hour:** the race writes an old claim and a sign of life with old dates, and the real command applies its real limit to them.

### What's left out

- **Four other situations from epic 3:** an old agent that finishes, or says it's alive, while another claims; a claim that isn't silent yet; and a finished task. The commands handle them, tested on one machine only.
- **Money, merging, and the limit of two tries for each task.**
- **The launcher:** nothing calls the sign of life every 15 minutes yet. Until something does, an agent that works for over an hour can lose its task.
- **Real projects:** because of these, the commands stay on the scratch repos.

## Tasks

| Task | Its one test | Needs | Done when |
| --- | --- | --- | --- |
| 1. Ignore Git settings that change what gets moved or pushed | The three commands, in four clones with unusual settings | | The tests pass and the judge approves the change |
| 2. Put takeover in the race program | The race program tells right evidence from wrong, for this one situation | | The same |
| 3. Fix what task 1's change broke | The three commands, in six more unusual setups | 1 | The same |
| Final proof, no new code | The finish line | 1, 2 and 3 | Three races in a row pass, counted by a judge from the logs |

Tasks 1 and 2 touch different files, so two agents can work on them at the same time. [tasks.md](tasks.md) has each one's closed list of wrong versions, and [leftovers.md](leftovers.md) says what happens to everything epic 3 left behind.

**Why task 1 is here:** with unusual Git settings, `claim` on main can still go wrong in two serious ways. It can move a local branch off unpushed work. And it can tell two agents that they have the same task, because Git reports a push that it never made. The charter fixes both kinds right away. Fixing them before the races means that the version that reaches main is the version that raced.

**If task 1 misses,** it closes as missed, and the races go ahead with the commands as epic 3's judges approved them. The finish line doesn't need it, but both bugs then stay.

**Task 3 was added** by the owner on December 28, 2026, before any race. Task 1's change had caused five bugs in rare setups, and the charter fixes a bug that a change caused right away. If task 3 misses, the owner gets one question.

**For each task:** the builder writes the test, the judge checks it against the closed list, the builder writes the code, quick checks run, and a judge checks the change. No code starts before the test has passed the judge.

**Early stop:** if the first race can't start, or the commands can't read GitHub's time there, the work stops and the owner gets one question.

### How much counting code this needs

About 50 lines, added to the counter that already worked in epic 2. A judge counts every race from the log anyway, so the program could do without. But epic 2's counter as it stands calls every right takeover a failure, because it doesn't know the record of the old claim's end. The addition also gives the same answer every time, and the next epics can build on it.

What stopped epic 3 was the size: twelve machines, five tasks, four later commands and a new counter. This is eight machines, one task and one added record.

## What reaches main

One pull request, which the owner merges: the three commands with their tests, and the specs of epics 3 and 4. The race program and its counter stay on the epic's branch. The judge confirms that the commands in the pull request are the exact version that passed the three races.

| On main at the end | Proven on GitHub? |
| --- | --- |
| Eight agents claim a free task | Yes, in epic 2, with an earlier version |
| One of eight takes over a silent task | Yes, by this epic |
| The commands read GitHub's time | Yes for `claim`, by this epic |
| `claim` leaves unpushed work alone, and the commands survive a lost reply | No, one machine only |
| `finish`, and the refusal of a finished task | No, one machine only |
| `alive`, and a fresh sign of life that protects a claim | No, one machine only |
| The old agent acts in the same second as a takeover | No, one machine only |
| Unusual Git settings, from task 1 | No, one machine only |
| A real hour of silence | No, nowhere |

The result file on main will say the same.

## What the owner chose

The builder writes each task's test, and the judge checks it before any code, as in epics 2 and 3.

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **Epic 1's branch:** new commits go on top of `claude/project-thread-lvg07t`, because the scratch repo starts races only for that branch.
- **A refused test comes off that branch:** epic 3's race test can never pass, because its race program won't be built. It stays readable at commit 8354872, which epic 3's report links to.
- **One changed line in an approved test:** epic 2's lost-reply test plants a claim with a fixed date. Under the 60-minute rule that claim is silent, so epic 3 gave it the current time. That line reaches main now.
- **More small fixes in one task than two:** one change in task 1 fixes three small bugs beside the two serious ones.
- **More than two small fixes in task 3 too:** it fixes five bugs of one change.
- **If task 1 misses,** its two serious bugs stay on main until a later epic.
- **One merge by the owner:** Warpurse's own merge script doesn't exist. The merged commit leaves out the race program, so it isn't the exact commit that raced. The judge compares the commands instead.
- **Done by hand:** assigning tasks, adding up the budget, and checking the cost after each run instead of during it.
- **Limits kept in a private document:** the private repo for them doesn't exist yet.
- **No constitution yet:** Warpurse has no monthly limits of its own.
- **No upkeep epic yet:** the known bugs that this epic drops stay listed, and nobody is assigned to them.

If task 2 fails its second try, the limits run out or the review date passes, the epic closes as missed.
