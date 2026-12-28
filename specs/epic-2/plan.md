# Epic 2: one task, one winner

Approved by the owner on December 28, 2026. Limits are kept out of this repo.

**Replaces:** [epic 1, claim and merge](../epic-1/report.md), which closed as missed on December 28, 2026.

**Outcome:** when several agents go for the same task at the same moment, exactly one gets it and the others are told it's taken.

**Review date:** January 8, 2027.

## Finish line

On GitHub, one unchanged version of the claim command wins this race three times in a row, with nobody stepping in:

1. Eight machines go for one free task in the same second.
2. Exactly one is told it has the task. The task has one claim record, with that machine's name and token.
3. The other seven are told it's taken.
4. Nothing else in the toy project was added, changed or removed.

**A run that fails:** a machine that ran the command answered with anything but the claim or `taken`, or two said they have the task, or nobody did, or the records break point 2 or 4. This is decided first, whatever else happened. The row starts again at zero.

**A run that doesn't count:** nothing above went wrong, but GitHub turned away no push as out of date, so the machines never collided, or fewer than eight started the command within one second after the shared start time. It neither adds to the row nor breaks it. After three of those in total, the work stops and the owner gets one question.

**How the judge can tell:** the public log shows each machine's start time and own output, every record of the toy project, and every commit on the records' `main` from before the race to after it. The judge counts from those, not from the program's own verdict.

### What's left out

- **Money:** a claim sets no dollars aside yet.
- **Runs that go silent, and finished work:** a claim made by this version never ends.
- **Merging,** and every part of epic 1's checks 2 to 8.
- **Real projects:** because of the first two, this version stays on the scratch repos.

## Tasks

| Task | Its one test | Needs | Done when |
| --- | --- | --- | --- |
| 1. Claim a free task | The race, on one machine, with every push made to collide | | The test passes, the judge approves the change, and one race on GitHub passes |
| 2. Survive a lost reply | The connection drops before or after the claim arrives, or GitHub never answers | 1 | Both tests pass and the judge approves the change |
| Final proof, no new code | The finish line | 2 | Three races in a row pass, counted by a judge from the logs |

They run one after another, so there's one builder at a time. [tasks.md](tasks.md) has each spec and the wrong versions its test must catch. [leftovers.md](leftovers.md) says what happens to everything epic 1 left behind.

**For each task:** the builder writes the test, the judge checks it against the agreed list, the builder writes the code, quick checks run, and a judge checks the change. No code starts before the test has passed the judge.

**Early stop:** if the first GitHub race can't start, because the scratch repos, their keys or the branch can't be used, the work stops and the owner gets one question.
