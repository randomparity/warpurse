# Warpurse epic 8: money

Approved by the owner on December 29, 2026. This epic's own limits are kept out of this repo. The amounts below belong to toy tasks and are made up.

Nothing in Warpurse knows what an agent may spend. This epic gives an epic a budget in the private records repo. A claim sets its task's amount aside in the same step, the launcher gives the agent that amount as its limit, and writes down what it reports it cost.

**Outcome:** in an epic with a budget, agents can't together be given more than the budget, and an agent that reaches its amount is stopped.

**Review date:** January 8, 2027.

## Finish line

1. **Twelve machines on GitHub, one budget.** The run below passes once, with the real Claude Code program and a stand-in for the model.
2. **One real agent.** The owner's own Claude Code, signed in as usual, is stopped by a small amount on a toy task, as described below.
3. **The same files on main.** `warpurse/__main__.py` and `warpurse/run.py` on main are byte for byte the ones that passed both.
4. **All test files of the commands pass** on the merged main, the eleven of today unchanged.
5. **The README says how to give an epic a budget, and what isn't covered,** as listed in [tasks.md](tasks.md).

### The run on GitHub

A stand-in for the model answers Claude Code's requests on each machine and reports a fixed use of tokens, so no model runs and nothing is charged. Claude Code is one fixed version, 2.1.358, and its key is made up. The toy epic has 500 cents and twelve tasks of 100 cents each. A second one has 250 cents and two tasks of 100, and one of its tasks has a claim of 100 cents that's been silent for two hours.

| Step | What happens | Right answer |
| --- | --- | --- |
| 1 | Twelve machines each claim their own task at the same moment | Five get it, and seven are refused with `budget` |
| 2 | The five start the launcher. Two agents finish early | Each one's cost is written down, from 20 to 40 cents |
| 3 | One agent never stops by itself | Claude Code stops by itself, and its cost is written down, from 90 to 120 cents |
| 4 | On one machine only the agent is killed by force. On another the launcher and the agent are | No cost is written down for these two |
| 5 | On the last of those machines somebody starts the launcher again for the same claim | It's refused with `started`, and no agent starts |
| 6 | The seven that were refused try again at the same moment | Exactly one gets its task, because the two early ones gave money back and the two killed ones didn't |
| 7 | In the second epic an agent takes over the silent task, then another claims the other one | The first gets it. The second is refused with `budget`, because the silent claim stays charged in full |

At the end, each epic's costs and amounts set aside add up to no more than its budget. Nothing else in the toy project was added, changed or removed. A judge who built nothing counts this from the machines' own logs. The program that plays the run gives no verdict. The run doesn't count if a machine isn't ready within 10 minutes, or if a command answers `gave up`.

### The real agent

One command on the owner's machine makes a records repo in a temporary folder there, with an epic of 30 cents and two tasks of 30 cents. Nothing goes to GitHub except the request for the time. It claims the first task and starts the owner's Claude Code, allowed to write files in that folder only, on work far longer than its limit: 500 numbered stories, one file each. The right answer: Claude Code ends by itself with its own message that the budget is reached, the cost that it reports is the one written down, rounded up to a cent, and a claim for the second task is refused with `budget`. If the agent ends before its limit, that run doesn't count, and there's one new one.

It checks what the stand-in can't: a real model, and a sign-in with a subscription. The result file says only whether it passed, and not the cost or the output, which holds a session's number.

## Where the spending is read

It isn't followed while the agent runs. Each agent the owner uses has a limit of its own, which is checked after every answer of the model and sees what the launcher can't.

| Agent | Its own limit | What it tells at the end | In this epic |
| --- | --- | --- | --- |
| Claude Code, with `-p` | `--max-budget-usd`, in dollars at list prices. Subagents count | The whole cost, also when the limit stopped it | Yes |
| IBM Bob, with `bob run` | `--max-cost`, in Bobcoins | The cost in Bobcoins | Later |
| Codex, with `codex exec` | A token budget for the whole session. OpenAI calls it under development, and it's off by default | Tokens, not dollars | Later |

- **An agent that can't be limited doesn't start** in an epic with a budget. For now that's everything but Claude Code with `-p`.
- **A cost that can't be read** counts as the whole amount, as the charter says.
- **The cost is Claude Code's own estimate** at list prices. A bill can differ, and a subscription isn't billed by it.
- **An epic without a budget** works as today, with any agent. Making a budget compulsory has to wait for Bob and Codex.

## What happens to the money

| Case | What's charged |
| --- | --- |
| Two agents claim, and there's room for one | GitHub accepts one push at a time. The other one looks again, sees less money and is refused |
| The agent ends under its amount | The reported cost. The rest is free for the next claim |
| It's stopped at its limit | The reported cost. What subagents spend while they're being stopped can be missing from it |
| It goes over its amount. The last answer can do that, and so can subagents that still run | The reported cost, so the epic can pass its budget by that much. The agent gets only 90% of its amount to make that rare |
| It crashed, was killed, or its machine went down | The whole amount |
| A claim was never started, or its command was refused | The whole amount, like any run without a cost |
| GitHub or its time couldn't be reached when the agent ended | The whole amount, until somebody writes the cost by hand |
| Its task was taken over after an hour of silence | The whole amount, and the new claim sets aside its own. So every new try uses up budget |
| The launcher was started twice for one claim | The second one is refused, or the amount could be spent twice |

**Unfinished work** stays where it is, on the agent's machine or its branch. Nothing is deleted and nothing is saved. The task can be taken by another agent an hour after the last sign of life, if there's money for it.

## Steps

1. **Publish.** One commit to main adds this folder.
2. **Build.** Three tasks, in [tasks.md](tasks.md), one after another: the commands, the launcher, then the programs that play both runs. Each has a test, a judge, the change and another judge.
3. **Run on GitHub.** The approved files go on `claude/project-thread-lvg07t`, because the scratch repo starts runs only for that branch. Before that, the run is rehearsed once on one machine with Claude Code 2.1.358 and the stand-in. If it doesn't end as the table says, no run is started. One comment there starts it.
4. **Run the real agent.** The owner starts one command.
5. **Pull request.** It holds the commands, the launcher, their tests and the README, and not the programs that play the runs. The owner merges it.
6. **Record.** After the merge, the finish line is checked on main, and one commit adds the result file.

### When something goes wrong

The judge decides which row applies.

| What happens | What follows |
| --- | --- |
| A test or a change is refused, or a run fails because of the commands or the launcher | That try at the task has failed. A new builder gets the second and last one, and both runs start over |
| A task's second try fails | The epic closes as missed |
| A change causes bugs, found before the runs | One round of fixes. What's left is filed. If any of that loses data, opens a security hole or breaks the finish line, the change is undone and the try has failed |
| A bug turns up once a run has started | It's filed, unless it loses data, opens a security hole or breaks the finish line. Then the try has failed |
| A run fails because of the program that plays it | That counts as a failed try at task 3 |
| A run fails for another reason, for example because GitHub lost a machine, or it doesn't count | One new run. The second time, the owner gets one question: change the epic, or close it as missed |
| The real agent's limit works differently with the owner's sign-in than with the stand-in | The same question |
| The limits run out, or the review date passes | The epic closes as missed |

## What stays open

- **An agent that hangs without spending** isn't stopped by a limit on money. It keeps its task and its amount until somebody closes it.
- **A budget has to be there before the epic's first claim, and every machine needs this version.** A claim made without an amount isn't limited, and after it every claim in that epic answers `unreadable budget` until the owner adds the amount to that claim's record.
- **An agent started without the launcher** isn't limited, and its cost isn't written down.
- **Epic 6's and epic 7's runs on GitHub** aren't repeated with the changed files. Their tests are.
- **Epics built in Claude's cloud,** as Warpurse's own have been, still have their budget kept by hand. The launcher doesn't work there.
- **The owner's minutes.** No command sees a question or a review yet, so there's nothing to charge.
- **Monthly limits for a project,** estimates from recent work, the new plan when a task costs double, and the limit of two tries.
- **An agent that cheats.** It runs as the same user as its launcher, so it could write records itself or start another agent. The limit is for agents that go too far, not for ones that work against it.
- **Codex and Bob.**

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **More than 20 bugs are waiting:** the charter then holds new epics.
- **The stop comes at the agent's next answer,** not at the next safe commit.
- **Agents can open the records repo.** The commands run as the agent's own user, so an agent can read the budget. The charter says it can't.
- **Epic 1's branch:** the run uses it, as in epics 5 to 7.
- **The builder writes the test,** and a judge checks it before the change is written. The charter doesn't say who writes it.
- **No merge script yet:** the owner merges the one pull request.
- **Done by hand:** assigning the work, adding up this epic's own budget, closing an epic whose money has run out, and checking the cost after each stretch instead of during it.
- **This epic's limits kept in a private document, and no constitution yet:** as in the epics before.
