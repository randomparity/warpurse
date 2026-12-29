# Warpurse epic 3: claims that end

Approved by the owner on December 28, 2026. Limits are kept out of this repo.

**Follows:** [epic 2, one task, one winner](../epic-2/plan.md), which was met. It takes up check 3 of [epic 1](../epic-1/report.md), which closed as missed.

**Outcome:** a finished task closes for good, and an agent that’s silent for 60 minutes loses its task to exactly one other agent.

**Review date:** January 8, 2027.

## Finish line

On GitHub, one unchanged version of the commands passes this race three times in a row, with nobody stepping in. Twelve machines each run one command in the same second, on five tasks of a toy project:

| Machines | What the records say before the race | What has to happen |
| --- | --- | --- |
| 1 to 6 claim `silent` | Claimed 2 hours ago, last sign of life 61 minutes ago | One gets it, and five are told `taken`. The old claim’s end and the new claim arrive in one commit |
| 7 finishes `late`, 8 claims it | The same, and 7 holds the old claim | Either 7 finishes and 8 is told `finished`, or 8 gets it and 7 is told `ended` |
| 9 says it’s alive on `waking`, 10 claims it | The same, and 9 holds the old claim | Either 9 keeps it and 10 is told `taken`, or 10 gets it and 9 is told `ended` |
| 11 claims `quiet` | Claimed 2 hours ago, last sign of life 50 minutes ago | It’s told `taken` |
| 12 claims `done` | Claimed 2 hours ago and finished | It’s told `finished` |

All these times are counted back from the shared start, by GitHub’s clock.

Then, one after another on `silent`: the old agent comes back, and both its sign of life and its finish are told `ended`. The new agent finishes. One more claim is told `finished`.

**A run that fails:** any other answer, or records that break one of these. This is decided first, whatever else happened, and the row starts again at zero.

- No task ever has two open claims.
- Nothing is added for a claim after it ended or finished.
- No claim ends less than 60 minutes after its last sign of life.
- Every success has its record, with a time that can be read, and every refusal adds nothing.
- No record is changed or removed, and nothing else in the toy project is added.

**A run that doesn’t count:** nothing above went wrong, but GitHub turned away no push as out of date, or fewer than twelve machines started within one second after the shared start. It neither adds to the row nor breaks it. After three of those in total, the work stops and the owner gets one question.

**How the judge can tell:** the public log shows each machine’s start time and own output, every record of the toy project, and every commit on the records’ `main` during the race. The judge counts from those.

### Why nobody has to wait an hour

The commands only read the times in the records. So the race writes a claim and a sign of life that are dated 61 minutes ago, and the real command decides with its real limit. The 60 minutes are fixed in the code. One setting, `WARPURSE_CLOCK`, changes where the time comes from. It’s for tests only: set wrongly, it ends live claims early. The race takes it out first. `quiet` shows that a claim isn’t ended early. The test on one machine checks both sides of the limit within ten seconds.

What this doesn’t show is a real hour passing on GitHub.

### What’s left out

- **Money:** ending a claim charges nothing yet.
- **The two tries for each task:** a silent claim can be taken over any number of times. The money epic has to count tries, because a failed try is what gets charged.
- **Merging:** `finish` closes the task but moves no code.
- **The launcher:** nothing calls the sign of life every 15 minutes yet. Whoever starts an agent has to.
- **Real projects:** because of these four, this stays on the scratch repos.

## Tasks

| Task | Its one test | Needs | Done when |
| --- | --- | --- | --- |
| 1. Leave the clone’s own work alone | A claim in a folder with unpushed work changes none of it | | The tests pass and the judge approves the change |
| 2. Show a sign of life, on GitHub’s clock | A machine whose clock is 3 hours wrong still writes the right time | 1 | The same. It starts with one run on GitHub that shows the time can be read there |
| 3. Finish a task | A finish counts once, and the task can’t be claimed again | 2 | The same |
| 4. Take over a silent claim | Eight copies go for a silent claim, and signs of life and finishes land at the worst moment | 3 | The same |
| 5. Put the race on GitHub | The race program tells right evidence from wrong | 4 | The same, and one race on GitHub passes |
| Final proof, no new code | The finish line | 5 | Three races in a row pass, counted by a judge from the logs |

They run one after another, because the first four change the same file. [tasks.md](tasks.md) has each spec and the wrong versions its test must catch. [leftovers.md](leftovers.md) says what happens to everything epics 1 and 2 left behind.

**Why task 1 comes first:** epic 2’s known bug 3 loses data, and the charter fixes that kind right away. Tried again on December 28, 2026: a claim pointed at the wrong folder took an unpushed commit off its branch and dropped the staged version of a file. The new commands would have the same fault, so the shared part is fixed before they exist.

**For each task:** the builder writes the test, the judge checks it against the agreed list, the builder writes the code, quick checks run, and a judge checks the change. No code starts before the test has passed the judge.

**Early stop:** if task 2’s first run shows that GitHub’s own machines can’t read the time, or a race can’t start, the work stops and the owner gets one question.

## What the owner chose

- **Who writes each task’s test:** the builder, and the judge checks it before any code, as in epic 2.
- **An agent that comes back after 60 silent minutes,** when nobody has taken its task, carries on and can still finish. So the charter’s “Loses its claim after 60 minutes” means that another agent may take the task from then on.

## Where this epic can’t follow the charter yet

- **Epic 1’s branch:** new commits go on top of `claude/project-thread-lvg07t`, because the scratch repo starts races only for that branch.
- **One changed line in an approved test:** epic 2’s lost-reply test plants a claim with a fixed time, which is now more than an hour old. Under the new rule that claim is silent and can be taken over, so task 4 gives it the current time.
- **One merge by the owner:** Warpurse’s own merge script doesn’t exist. The judge confirms that the commands in the pull request are the exact version that passed the three races.
