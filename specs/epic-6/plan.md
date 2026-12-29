# Warpurse epic 6: takeover on main

Approved by the owner on December 29, 2026. Limits are kept out of this repo.

The takeover commands passed their races in [epic 5](https://github.com/randomparity/warpurse/blob/main/specs/epic-5/result.json), but they're only on a branch. This epic brings them to main in one pull request, without the rare bug that can give two agents the same task.

**Outcome:** main holds the commands that give a silent agent's task to exactly one other agent.

**Review date:** January 8, 2027.

## Finish line

1. **One version, raced and merged.** `warpurse/__main__.py` on main is byte for byte the file that passed epic 5's takeover race three times in a row on GitHub. The race's points, and its rules for a race that fails or doesn't count, are [epic 5's](https://github.com/randomparity/warpurse/blob/main/specs/epic-5/plan.md#finish-line), unchanged.
2. **The rare bug isn't in it.** A new test puts an agent with that unusual clone beside an agent with an ordinary one. The first gets the task and the second is told `taken`. The test fails on 631e8c4, the version that raced in epic 5.
3. **The clone's own branches stay where they are,** whatever its fetch setting maps GitHub's `main` to. The approved test of unusual settings, with one more setting, shows it.
4. **All ten test files of the commands pass** on the merged main.
5. **The README says what isn't ready,** as listed in [tasks.md](tasks.md).

## The way there

The rare bug comes from how epic 4 made the commands reach GitHub: they rebuild the clone's settings for `origin`. The other four bugs that its last task caused come from that too.

**This epic takes the commands from before that work,** e87b693, and leaves the settings alone. None of those five bugs has to be repaired. Two kinds of options go on the calls that reach GitHub:

- **Two on the push,** which main's `claim` already has since pull request 3.
- **Three that keep Git from moving the clone's own branches,** one on the fetch and two on the push. With an unusual fetch setting, which stores GitHub's branches as the clone's own, main's `claim` can move a branch off unpushed work today. The commands' spec promises that it doesn't. The owner chose to fix this here. It comes before the races, because the file that races has to be the one that's merged.

Tried on one machine, before the build:

| | 631e8c4, raced in epic 5 | Main's two options only | This epic's version |
| --- | --- | --- | --- |
| The rare bug | Two agents get one task | One does | One does |
| The clone's own branches | Stay | Can move | Stay |
| The eight other test files that exist already | Pass | Pass | Pass |
| A whole race on one machine | Passed in epic 4 | Passes | Passes |

A repair of 631e8c4 was not chosen: it would be a third round of fixes to the same design.

**What this version costs:**

- It needs Git 2.29 or newer, from October 2020, because older versions don't know one of the options. That's from Git's release notes, not tried.
- In a clone where Git can't store `refs/remotes/origin/main`, a command ends in `gave up`. A leftover lock on it does that on main today. New is that a clone which doesn't use that name is affected too, for example one with a ref called `refs/remotes/origin`. Nothing is claimed.
- A clone set up as a mirror still ends in `gave up`, as on main today.

## Steps

1. **Publish.** One commit to main adds this folder, and epic 3's plan, leftovers and task specs, which describe the commands and are only on the branch today.
2. **Build.** One task, in [tasks.md](tasks.md): the two tests, a judge, the change, another judge.
3. **Race.** The approved command file goes on `claude/project-thread-lvg07t`, because the scratch repo starts races only for that branch. A comment there starts each race, one at a time, until three in a row pass. A judge who built nothing counts them from the machines' own logs, with epic 5's checks by hand.
4. **Pull request.** It holds the raced file and nothing that main doesn't need. The owner merges it.
5. **Record.** After the merge, the finish line is checked on main, and one commit adds the result file.

### When something goes wrong

The judge decides which row applies.

| What happens | What follows |
| --- | --- |
| A test or the change is refused, or a race fails because of the command | That try has failed. A new builder gets the second and last one, and the row of races starts at zero |
| The second try fails too | The epic closes as missed |
| The change causes bugs, found before the races | One round of fixes, before the races. What's left is filed. If any of that loses data, opens a security hole or breaks the finish line, the change is undone and the try has failed |
| A bug turns up once the races have started | It's filed, unless it loses data, opens a security hole or breaks the finish line. Then the try has failed |
| A race fails because of the race program, or nobody can tell why | The work stops, and the owner gets one question: change the epic, or close it as missed |
| A race fails though the command followed its spec, for example because GitHub couldn't be reached | One new row on the same version. The second time, the owner gets one question |
| Three races in total don't count, or one can't start | The same question |
| Main's command file changes before the merge | The work stops, and the owner gets one question: race the combined version, or close the epic as missed |
| The limits run out, or the review date passes | The epic closes as missed |

## What would be proven

| | Afterwards |
| --- | --- |
| One of eight agents takes over a silent task, with the exact file on main | On GitHub |
| The rare bug isn't there, and the clone's own branches stay | On one machine |
| `alive`, `finish`, and the refusal of a finished task | On one machine |
| A claim that isn't silent yet is left alone, and lost replies | On one machine |
| Agents whose clones push to different addresses, such as a fork | No. Two of them can both be told that they have the task, as on main today |
| A real hour of silence | No, nowhere. The race plants records with old dates |

**The commands still aren't ready for a real project.** On main today, `claim` never ends another agent's claim. After the merge it ends any claim that has been silent for 60 minutes, and nothing calls `alive` yet. So an agent that works for over an hour can lose its task. A later epic has to make something call `alive`.

**Every command needs GitHub's time.** Main's `claim` works without it today. After the merge, a machine that can't read the time from github.com gets `gave up` for a free task, and for one that another agent holds. Claude's cloud sessions are such machines.

**Different push addresses stay filed.** An agent whose clone reads one repo and pushes to another can claim a task, but can't show signs of life or finish it. No single option on a call fixes it, and in this epic's races all agents push to one address. It has to be settled before a project uses forks.

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **More than 20 bugs may be waiting:** the charter then holds new epics. About 25 are open, not counting gaps in tests, and few have a failing test. Four of them end with the design that this epic leaves out, and it fixes a fifth.
- **Epic 1's branch:** the races use it, as in epic 5.
- **The builder writes the test,** and a judge checks it before the change is written. The charter doesn't say who writes it.
- **No merge script yet:** the owner merges the one pull request.
- **Done by hand:** assigning the work, adding up the budget, and checking the cost after each stretch instead of during it.
- **Limits kept in a private document, and no constitution yet:** as in the epics before.
