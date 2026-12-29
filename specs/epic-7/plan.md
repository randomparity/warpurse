# Warpurse epic 7: signs of life

Approved by the owner on December 29, 2026. Limits are kept out of this repo.

An agent that works for over an hour can lose its task today, because nothing calls `alive`. This epic adds a launcher: a command that starts an agent, shows signs of life while it runs, and stops when it stops.

**Outcome:** an agent that's working keeps its task for as long as it runs, and one that has crashed loses it after an hour, once another agent asks for it.

**Review date:** January 8, 2027.

## Finish line

1. **A real hour on GitHub.** The run below passes once, with twelve agents on twelve machines and nobody stepping in.
2. **The same file on main.** `warpurse/run.py` on main is byte for byte the one that passed. `warpurse/__main__.py` doesn't change, so epic 6's proof still holds.
3. **All eleven test files of the commands pass** on the merged main.
4. **The README says how to start an agent, and what isn't covered,** as listed in [tasks.md](tasks.md).

### The run

Each of twelve machines claims a task of its own and starts the launcher with a stand-in for an agent: a small script that starts a second process, waits, and calls `finish` at the end. No model runs. The interval of 15 minutes and the limit of 60 are the real ones, and so is the waiting. Another machine plays the other agent.

Minute 0 is when all thirteen machines are ready. If one isn't ready within 10 minutes, or a first sign comes after minute 4, the run stops there and doesn't count.

| Minute | What happens | Right answer |
| --- | --- | --- |
| 0 | Twelve claims, then twelve launchers | Twelve claims, each with a first sign of life |
| 5 | On two machines only the agent is killed. On two others the launcher and the agent are, as when a machine goes down. On four others both are frozen, as on a laptop that sleeps | The first two launchers exit with 137. No more signs from any of these eight |
| 50 | The other agent goes for all twelve tasks | Twelve times `taken` |
| 64 | It goes for all twelve again | `taken` for the four that still work. It gets the other eight, each in one commit with the old claim's end |
| 70 | The four frozen machines wake up | Each launcher is told `ended`. Within 3 minutes its agent and the second process are gone, and it exits with 3 |
| 72 | The four that still work call `finish`, and their agents end | `finished`, and the launcher exits with the agent's own code |
| 75 | The other agent goes for those four | Four times `finished` |

The four that worked also have their signs 13 to 17 minutes apart by GitHub's time, from their claim to their finish. Nothing else in the toy project was added, changed or removed.

A judge who built nothing counts this from the machines' own logs. The program that plays the run gives no verdict.

## Why a launcher

| Way | What's wrong with it |
| --- | --- |
| The agent calls `alive` itself | It can't during a long build or test, and it can forget. Each call costs model spending |
| A hook in the agent | Each kind of agent needs its own, and a hook is silent during a long step |
| A timer on the machine | It outlives a crashed agent and keeps the task for good |
| **A launcher that starts the agent** | None of these. It knows when the agent's process ends. It works for any agent that runs as a command in a terminal |

It's a new file and not a fourth command in `warpurse/__main__.py`, because that file is the one that raced. Later epics can build on it: the launcher can make the claim, set money aside before it starts the agent, and write down what the run cost once it ends.

## Which hard cases this settles

| Case | Settled? |
| --- | --- |
| The agent crashes or ends | Yes. The signs stop with it |
| The whole machine goes down | Yes. The task is free after an hour |
| The task was taken, because a laptop slept or the network was gone for over an hour | Yes. The next sign is told `ended`, and the launcher stops the agent. That can take up to 15 minutes after waking |
| GitHub or its time can't be reached for a while | Yes. The agent carries on, and the next sign tries again. Two misses in a row are safe. After three, another agent can take the task in the moments before the next sign lands |
| Only the launcher is killed, by force | No. The agent works on without signs and can lose its task after an hour. It can't finish it then, so two agents never finish one task |
| The agent runs but is stuck, or waits for a person who has left | No. It keeps its task until somebody closes it. The spending limit in the money epic is meant to stop it |
| The agent ends, and its work waits for a judge | No. The claim lasts up to an hour more. Until there's a merge step, the review has to run inside the launched command |

## Steps

1. **Publish.** One commit to main adds this folder.
2. **Build.** Two tasks, in [tasks.md](tasks.md): the launcher, then the program that plays the run. Each has a test, a judge, the change and another judge.
3. **Run.** The approved files go on `claude/project-thread-lvg07t`, because the scratch repo starts runs only for that branch. One comment there starts it. The session that started it ends its turn, so the wait uses no model. The main chat starts a new one, which collects the logs and gets the judge.
4. **Pull request.** It holds the launcher, its test and the README, and not the program that plays the run. The owner merges it.
5. **Record.** After the merge, the finish line is checked on main, and one commit adds the result file.

### When something goes wrong

The judge decides which row applies.

| What happens | What follows |
| --- | --- |
| A test or a change is refused, or the run fails because of the launcher | That try at the task has failed. A new builder gets the second and last one, and the run starts over |
| A task's second try fails, or the run fails a second time because of the launcher | The epic closes as missed |
| A change causes bugs, found before the run | One round of fixes. What's left is filed. If any of that loses data, opens a security hole or breaks the finish line, the change is undone and the try has failed |
| A bug turns up once the run has started | It's filed, unless it loses data, opens a security hole or breaks the finish line. Then the try has failed |
| The run fails because of the program that plays it | That counts as a failed try at task 2 |
| The run fails because of the commands on main | The work stops, and the owner gets one question: change the epic, or close it as missed |
| It fails though all of them followed their spec, for example because GitHub lost a machine, or it doesn't count, or nobody can tell why | One new run. The second time, the owner gets the same question |
| Main's command file changes before the merge | The same question |
| The limits run out, or the review date passes | The epic closes as missed |

## What would be proven

| | Afterwards |
| --- | --- |
| A working agent keeps its task past an hour, and a crashed one loses it, in real time | On GitHub |
| An agent whose task was taken while it was frozen is stopped | On GitHub, frozen by a signal. No real laptop slept |
| `alive`, `finish`, a finished task that's refused, and a claim that isn't silent yet being left alone | On GitHub, for the first time |
| Twelve launchers side by side on one records repo | On GitHub |
| Missed signs, Ctrl-C, and an agent that uses the terminal | On one Linux machine |
| A real coding agent, such as Claude Code, Codex or Bob | No. Only the stand-in |
| macOS | No. Written for it, not tried |

## Could a real project use the commands afterwards?

For a trial, yes, with agents that run as a command in a terminal on machines that can read the time from github.com. These limits stay, and the README lists them:

- **Stuck agents** keep their task until somebody closes them.
- **A launcher killed by force** leaves its agent working without signs.
- **Reviews** have to run inside the launched command, or end within an hour of it.
- **Agents in an editor window or in Claude's cloud** aren't covered. The first have no command that ends with the work, and the second can't read GitHub's time.
- **One address:** all clones fetch from and push to one repo, not to forks.
- **By hand:** adding a task to the records, and holding to a budget.

Neither the forks nor GitHub's time in cloud sessions belongs here. The finish line needs neither, so both stay filed.

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **More than 20 bugs may be waiting:** the charter then holds new epics. About 25 are open, not counting gaps in tests, and few have a failing test. None of them can break this finish line. About a third are in the race programs. A clean-up fits best after this epic, when it's clear which of those programs are still needed.
- **Epic 1's branch:** the run uses it, as in epics 5 and 6.
- **The builder writes the test,** and a judge checks it before the change is written. The charter doesn't say who writes it.
- **No merge script yet:** the owner merges the one pull request.
- **Done by hand:** assigning the work, adding up the budget, and checking the cost after each stretch instead of during it.
- **Limits kept in a private document, and no constitution yet:** as in the epics before.
