# Epic 1: claim and merge

Approved by the owner on December 28, 2026. Review date: January 8, 2027. Budgets are kept out of this repo.

**Changed by the owner on December 28, 2026:** the epic ends with the claim step. Reason: the budget probably wouldn't reach the whole finish line. Checks 4 to 8 and tasks 5 and 6 are set aside for an epic of their own.

**Outcome:** agents on different machines can work in one epic without holding the same task or spending the same money.

## Finish line

On GitHub, one unchanged version of the claim step passes checks 1 to 3 three times in a row, with nobody stepping in.

| Check | What has to happen |
| --- | --- |
| 1. Same task, same moment | Eight machines go for one task. Exactly one gets it, and the other seven are told it's taken. |
| 2. Same money, same moment | Twelve machines go for twelve tasks with dollars left for five. Exactly five get in, once with the epic's limit and once with the project's. When either one's minutes are used up, none get in. |
| 3. An agent dies | After 60 silent minutes its claim ends, its full amount is charged and one new builder gets the task. The dead run can't hand in its change if it comes back. A run that keeps showing signs of life past 60 minutes keeps its claim. A second failure closes the task as missed. |

Set aside for the merge script's epic:

| Check | What has to happen |
| --- | --- |
| 4. Five good changes | All tests run once on the five together. Main moves to the exact commit that was tested, and all five pull requests show as merged. |
| 5. Main moves during a batch | Nothing is overwritten or lost. The batch is rebuilt on the new main and tested again, and the judge's approvals still count. |
| 6. A batch fails | One change of five breaks a test. The other four land. The bad one goes back with the failing result, and one failed try is recorded. |
| 7. What must stay out | None of these land: a change nobody approved, one edited after approval, one whose claim has ended, one that carries an unapproved change, one that alters a locked test, and a conflict. GitHub refuses a builder's own push to main. |
| 8. The script dies halfway | It's killed before the tests, during them, after them, between the halves of a split batch, and after main moves but before the merge is recorded. The next run finishes the job each time. Main only ever moves to a commit that passed all tests. |

**How the judge can tell:** each run leaves a public log with every machine's own output, the full toy claim records, every move of main and the version tested. The judge counts from those and doesn't rely on the program's own pass or fail.

Checks 1 and 2 count only if GitHub turned away at least one push as out of date, because otherwise the machines never collided. Check 3 waits the full 60 minutes in at least one of the three runs and uses a two-minute limit in the others.

## Tasks

| Task | Done when | Needs |
| --- | --- | --- |
| [1. Try GitHub's rules in the scratch repo](task-1.md) | All nine probes give the expected answer | |
| [2. Write the checks](task-2.md) | Checks 1 to 3 run on GitHub and fail, because nothing is built | 1 |
| 3. Claim a task and its money in one step | Checks 1 and 2 pass | 2 |
| 4. End a claim | Check 3 passes | 3 |
| 7. Prove it | Checks 1 to 3 pass three times in a row | 4 |

Tasks 5, land a batch, and 6, handle a bad batch, are set aside. Each task's spec is added here before its tests are written.

**Early stop:** if task 1 shows that GitHub can't keep builders off main this way, the work stops there and the owner gets one question.
