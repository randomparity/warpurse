# Warpurse charter

Approved by the owner on December 28, 2026.

Warpurse is an agentic development workflow that refuses work serving no stated goal and stops work that has used up its budget.

## Problem

In kdive and hmcpctl, almost every recent issue belongs to a release or an epic, and the work still outgrows its purpose. The plan for hmcpctl 0.3.0 said on December 11, 2026 that the release’s content had merged. Another 223 issues joined it by December 28, and it hadn’t been released. No step compared the growing work with what the release was for, or showed what it took from the owner.

## Goal

Every change an agent makes moves a goal closer to a finish line the owner has set, within the owner’s limits on their own time and on model spending, or it doesn’t get made.

## Three levels of goals

- **Constitution, one per project:** its purpose, what’s out of scope, which changes are risky, and monthly limits on the owner’s time and on model spending. Only the owner changes it, and gives a reason.
- **Epic, several at once:** an outcome in one sentence, a finish line that can be checked, a budget and a review date. Only the owner opens one. The owner can change it while it’s open, and gives a reason.
- **Task, one agent each:** one change, with a spec, one locked test and an amount set aside for it.

An epic ends when it’s met, missed or dropped, and its open tasks close with it. One upkeep epic per project stays open, with its own monthly budget, for broken builds, security fixes and maintenance.

## How work gets in

1. An agent plans the epic’s tasks. Each has one test, and a spec that defines every success, refusal and retry before that test is written. The tasks that the finish line needs come first, and the rest wait until its proof has run once. An urgent fix that it doesn’t need goes to the upkeep epic instead.
2. A judge settles the list of wrong versions that each test must catch, and checks that the task serves the finish line. Code checks that it fits the budget.
3. An epic that replaces a missed one names it. The planner reads the missed epic’s report and result file, and the plan marks every leftover as reuse, redo or drop. The judge checks those marks before the owner sees the plan.
4. The owner approves the plan once.
5. Work found later joins without the owner if it passes the same checks. A lesson from a failure can join too, without a test or a link to the finish line, if it fits the budget and the judge accepts its proof. Anything else is closed with the reason and saved as an idea for a later epic.
6. An agent claims a task and sets its amount aside in one step, so two agents can’t hold the same task or spend the same money.

The owner can overrule a refusal by changing the epic or the constitution, so every exception is on record.

## How work is built and merged

- **Order:** spec, failing test, build, quick checks, judge, batch, main. No step starts before the one ahead of it has passed. A task’s test is written when the task starts. A task that depends on another waits until that one is built, and the rest can run at the same time.
- **Judge:** a separate agent session that doesn’t see the builder’s explanation. Before the build starts, it checks the failing test against the agreed list of wrong versions, and a second check covers only that list. Any other gap in the test is filed as a bug. It holds the task only if it breaks the epic’s finish line, loses data or opens a security hole. A builder never merges its own work.
- **Merging:** Warpurse’s own script tests approved changes together in batches. The judge’s approval lasts until the change is edited, and the exact commit that passed all tests becomes main.
- **What the owner reviews:** risky changes, in one daily list, and a few random merges afterwards.
- **Failure:** a task that fails its last allowed try closes as missed.

## Bugs found along the way

Every bug is filed when it’s found. Without a failing test, it’s only suspected.

- **Fixed right away:** a bug the change caused, one that loses data, opens a security hole or breaks the epic’s finish line, and a small one in a file the task already touches.
- **When a change causes bugs:** they get a set number of rounds of fixes. Any bug still there after the last round, or caused by it, is filed and the work goes on. If one of those loses data, opens a security hole or breaks the epic’s finish line, the change and its fixes are undone, and that counts as a failed try.
- **Fixed by maintenance:** every other confirmed bug, worst harm first.
- **What holds a release:** only a bug that loses data, opens a security hole, or breaks something that worked in the last release. Other confirmed bugs are listed in the release notes, with any workaround.
- **Security holes:** kept private until they’re fixed.

## How the budget works

- **Units:** the owner’s own time, in minutes, and a ceiling on model spending. Both apply to the project and to each epic.
- **What counts as the owner’s time:** every plan, question, risky change and random check, and every stopped run the owner has to restart. A second round on the same item counts again. Merges the judge decides aren’t charged.
- **How time is measured:** Warpurse records each of these as it happens. The owner sets a charge in minutes for each kind, with more for larger reviews, and can correct any entry. The total is an estimate, because records can’t show how long the owner worked.
- **How spending is estimated:** agents don’t estimate their own cost. Each project starts from a fixed amount for each task size, then uses what its recent work cost, failed runs included.
- **What’s charged where:** work on tests, tools and process is charged to the epic it supports.
- **When a task costs double its amount:** no new task starts until an agent has planned the remaining work again and the judge has checked the new plan. Tasks already running carry on. The owner is asked only if the rest no longer fits the budget, and then chooses what to cut.
- **When either runs out:** work stops at the next safe commit, no more questions are sent, and the epic closes as missed. The judge writes one report, which isn’t charged. A result file beside it lists what’s proven, unproven and still open. The owner stops there or opens a smaller epic with its own budget. That epic pays only for its own work, and the owner sees what the outcome has already used before approving the plan. No answer means it stays stopped.
- **Fixed rules:** no agent can raise a budget, and a missed epic never gets more. A guess the owner has to correct is charged like a question. A run with no record is charged everything set aside for it.

## Where the records live

The project’s repo shows its purpose, finish lines, specs, tests, pull requests and the judge’s reasons. It also keeps each missed epic’s report and result file, without money or minutes. Lessons from failures are kept there too, also without money or minutes. A separate private repo holds limits, budgets, claims and spending, and agents can’t open it.

## Starting values

These are guesses. The owner replaces them with what the first epics record.

| Rule | Starting value |
| --- | --- |
| Epics open at once | 3, plus upkeep |
| Tries for each task | 2, the second by a new builder |
| Rounds of fixes for bugs a change caused | 1 |
| Changes in one batch | Up to 5 |
| Random checks after merging | 3 a week |
| A run that goes silent | Loses its claim after 60 minutes |
| Small bug fixes inside one task | 2, each using at most a fifth of the task’s budget |
| Maintenance | Once a week, and before each release |
| Bugs still waiting | Checked again after two releases or 60 days, whichever comes first |
| Most confirmed bugs waiting | 20, then new epics wait |
| Recent costs | The shortest of 7, 14 or 30 days that holds 20 finished tasks of a size |

Limits in money and minutes are set in the private repo, not here.

## Out of scope

- Issue tracking, status labels and dashboards beyond what GitHub already does, apart from the claim and spending records
- Building and deploying releases, apart from what holds one and the list of known bugs
- Rewriting build and review steps that Adept already does well. The merge step is the exception
- Choosing goals for the owner

## How to tell it’s working

- For any merged change, the records show its epic, what it cost and the owner’s time charged to it.
- Some requests are refused, and the owner agrees with the refusals.
- No epic passes its budget and stays open.
- Each epic shows time spent on its outcome apart from time spent on the tests, tools and process around it.
- If Warpurse’s own goal isn’t met by its review date and the owner doesn’t renew it, Warpurse is retired. That date is set when the trial starts.

## Trial

The first epic runs as a trial on one project, after the owner picks it. Its limits are kept with the other budgets, in the private repo.
