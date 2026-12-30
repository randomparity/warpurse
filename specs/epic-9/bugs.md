# What became of every known bug

The result files of epics 2 to 8 list 84 entries. Planning this epic added five: two that the fix in pull request 3 had left in a private report, and three new ones. "E7 bug-4" is bug-4 in [epic 7's result file](../epic-7/result.json). Everything marked "seen" was shown again on main at 4e8068a on December 30, 2026.

| | Entries |
| --- | --- |
| Already fixed, or part of code that was never merged | 9 |
| Said twice | 2 |
| Faults in the commands or the launcher | 32: 3 to fix, 17 kept in ten issues, 12 dropped |
| A wrong number in a spec | 1, fixed |
| Gaps in tests | 34: 2 kept in one issue, 32 dropped |
| Faults in the programs that play a run on GitHub | 11, all dropped |

Of the 32 faults, 24 could be shown again today, so they count as confirmed, and 8 as suspected. That's past the charter's limit of 20. This epic leaves 10 issues for faults and one for gaps.

## Fixed in this epic

| Bug | Seen |
| --- | --- |
| New: a run that the model refused before any answer keeps its whole amount charged | Seen |
| E7 bug-4: the launcher's 15 minutes stand still while a machine sleeps | Seen, with a clock moved ahead |
| E7 bug-5: with an empty entry in PYTHONPATH, a file in the agent's folder can keep the launcher from starting | Seen |
| E7 bug-8: epic 3's spec says that a live agent can miss three signs. Two are safe | By reading |

## Kept, one issue each

Worst harm first.

| | Bug | From | Who would meet it, and the way around | Seen |
| --- | --- | --- | --- | --- |
| 1 | Agents whose clones push to different addresses, such as a fork, can both get one task. One whose clone fetches from another address than it pushes to can claim, but not use `alive` or `finish` | E6 bug-3 and bug-4 | A project that works with forks of the records repo. All clones use one address, as the README says | Seen |
| 2 | A lock that a killed Git left on `refs/remotes/origin/main` makes every command in that clone give up. The launcher says nothing, so a running agent can lose its task after an hour | E3 bug-2 | After a crash or a full disk. Delete the lock file that Git's message names | Seen |
| 3 | Many claims at the same moment turn each other away. With twelve, one needed 52 of its 90 seconds, so with more a claim could give up | E7 bug-7 | More than twelve agents started together. Start them a few seconds apart | Suspected. In epic 7 none gave up |
| 4 | An agent that suspends only itself keeps its task, because the launcher goes on sending signs | E7 bug-1 | Someone who suspends an agent in a terminal and forgets it. End the launcher | Seen |
| 5 | A second start of the launcher for one claim sends a sign before it's refused, so a dead agent's task is held for up to an hour more | E8 bug-6 | Anyone who starts the same command again after a crash. Claim again after the hour instead | Seen |
| 6 | An option that makes Claude Code end at once without a cost, such as a mistyped one, keeps the whole amount charged. So does a prompt that starts with a hyphen and a space. One that starts with a hyphen and a letter or digit is refused without the reason | E8 bug-2 and bug-4 | A mistyped command, or a prompt taken from a file that starts with `---`. Write the cost by hand with `spent` | Seen |
| 7 | If `claude` is found but can't be started, that shows only after `start`, so the amount stays charged | E8 bug-1 | A broken installation. Write 0 with `spent` | Seen |
| 8 | An error that can't go away is tried again for 90 seconds, and the answer is only `gave up`. Examples: no name set in Git, a broken or mirror clone, a damaged `refs/remotes/origin/main` or one that can't be stored, and signed pushes | E2 bug-4, E3 bug-4, E4 bug-3, E6 bug-2, one from pull request 3, and a new one | A new machine without a name set in Git. Git's own message on stderr says what's wrong | Seen |
| 9 | The agent's output is printed before its cost is written down, so the cost waits until somebody reads the output | E8 bug-3 | A launcher whose output goes to `less`. Send it to a file | Seen |
| 10 | When the launcher stops an agent, a process that the agent starts while it's ending can be left running | E7 bug-2 | An agent that starts something at its own end. End it by hand | Suspected |
| 11 | Gaps in the launcher's tests: a late sign after waking, a separate sender, a relative `--records`, early signals, `nohup`, a command that can't start, the 120-second stop, and a launcher that lingers after its agent | E7 bug-9 and E8 bug-10 | Whoever changes the launcher next | By judges |

## Dropped: faults that no real project would meet, or that harm nothing

| Bug | Why |
| --- | --- |
| E2 bug-2: what a stopped Git had printed is lost | Only a message is missing |
| E3 bug-5: a clock that answers a letter at a time keeps a command running past 90 seconds. Seen | GitHub doesn't answer like that. Nothing is claimed |
| E3 bug-6 and E8 bug-8: a record with 100,000 brackets crashes `finish`. Seen | No command writes such a record |
| E3 bug-7: a claim that sleeps two hours halfway can write its own record again | No task gets two claims, and the launcher is refused before it starts the agent |
| E3 bug-8 and E8 bug-7: signs of life make a claim slower. Seen: 24 seconds with 1,000 | It gives up at about 3,500 signs, which is 36 days of work on one task |
| E4 bug-6: with one setting, a command adds GitHub's tags to the clone. Seen | Harmless |
| E6 bug-1: a link made by hand from `refs/remotes/origin/main` to local `main` makes a command move local `main`. Seen | Nobody makes that link in a records clone, and the README now says that nobody works there |
| E7 bug-3: with stderr closed, the launcher ends with 1 and not 3 | The agent is stopped all the same |
| E7 bug-6: an agent ended by force may leave the terminal in an odd state | Never reproduced, and `reset` repairs it |
| E8 bug-5: a process left behind can spoil the agent's last output | Claude Code keeps the output of what it starts apart from its own. The amount stays charged, so nothing is overspent |
| From pull request 3: a Git older than 2.7 may fail | The README asks for 2.29 |
| New: a claim answers `no such task` when somebody fetches another branch in the same clone at that very moment. Seen, with a fetch in an endless loop | The README now says that nobody works in that clone. Nothing wrong can be pushed |

## Dropped: gaps in tests

E2 bug-8 and bug-9, E3 bug-9 to bug-26, E4 bug-12 to bug-22, and E8 bug-9. Each says that a wrong version of a command would pass one test. None is a fault in the commands, and most were found by a judge who had already approved the code.

They were worst where a wrong version could erase another agent's record or an owner's work. That was checked again with two wrong versions of today's `warpurse/__main__.py`:

- **A push that's forced after it was turned away** still passes `test_finish` and `test_alive`. But all five commands now push through the same few lines, and `test_claim_race`, `test_takeover` and `test_money` catch it.
- **A `finish` that resets the clone** passes `test_finish`, and `test_git_settings` catches it.

Whoever changes a command gets a judge's new list of wrong versions anyway, and can read the old ones in the result files.

## Dropped: faults in the programs that play a run

E2 bug-6, bug-7 and bug-10, E4 bug-7 to bug-11, E6 bug-5, E7 bug-10 and E8 bug-11. Those runs are over, and a judge counted each one from the machines' own logs. Every new run gets its own program and test. The nine gaps of epic 1 and the eight open gaps of epic 3 belong to tests that never reached main. Epic 1's are for the merging epic to read.

## Already fixed or gone

E2 bug-1, bug-3 and bug-5, E3 bug-1 and bug-3, and E4 bug-1, bug-2, bug-4 and bug-5. The leftover `index.lock` of E2 bug-1 was tried again, and the claim succeeds.
