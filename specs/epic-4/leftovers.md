# Leftovers

Every item that epic 3 left behind, with one mark. **Drop** means dropped from this epic only. What epics 1 and 2 left was marked in [epic 3's list](https://github.com/randomparity/warpurse/blob/8354872/specs/epic-3/leftovers.md). What epic 3 didn't settle is below.

## Epic 3's leftovers

| Item | Mark | Why |
| --- | --- | --- |
| `github-clock` | Reuse | Proven. In the race, `claim` reads the time there itself for the first time |
| `folder-fix` | Reuse | On main since pull request 2. The race runs it on GitHub for the first time |
| `alive` | Reuse | Approved on one machine, and still unproven on GitHub at the end. Task 1 changes the part it shares |
| `finish` | Reuse | The same |
| `takeover` | Reuse | This epic proves it. Task 1 changes the part it shares |
| `command-spec` | Reuse | Nothing in it changes. It comes to main with the commands |
| `race-test` | Drop | Refused twice, for five situations at once. Task 2 has a new test for one |
| `race-program` | Redo | Task 2, for one situation |
| `final-proof` | Redo | Three races, for one situation |

## Epic 3's open gaps, all in the refused test

| Gap | Mark | Why |
| --- | --- | --- |
| 1. Wrong failures from machines 7 and 9 pass | Redo | Those machines are gone. The same gap for this race is closed in task 2, rows 14 and 15 |
| 2. A success of the wrong kind from machines 7, 9 and the new agent passes | Drop | None of them is in this race |
| 3. The old agent's later commands may never have run | Drop | There are no later commands |
| 4. A takeover of `late` or `waking` without its new claim passes | Drop | Those tasks are gone |
| 5. A file that turns into a link passes | Drop | The commands can't write one, and the commit list in the log shows it |
| 6. A machine that ran but couldn't report looks like one that never started | Drop | The run doesn't pass either way, and the machine's own log shows its answer |
| 7. All machines late: not defined | Redo | Defined in task 2 and the final proof |
| 8. The test wants certain words in the reasons | Redo | The new test compares only the verdict |

## Epic 2's bugs

| Bug | Mark | Why |
| --- | --- | --- |
| 1, 3 and 5 | Reuse | Fixed on main by pull request 2 |
| 7. A claim record without the time passes | Redo | Task 2, row 7, for the new race. The counter on main keeps the bug |
| 2, 4, 6, 8, 9 and 10 | Drop | As in epic 3: none loses data or lets two agents have a task |

## Epic 1's leftovers

| Item | Mark | Why |
| --- | --- | --- |
| Merging, money and check 2 | Drop | Not in this epic |
| `setup`, `probes` and `race-harness` | Reuse | The scratch repos, what the probes found and the race program are as epic 3 left them |

## Epic 3's known bugs

| Bug | Mark | Why |
| --- | --- | --- |
| 1. An unusual fetch setting moves local `main` off unpushed work | Fix, task 1 | It loses work |
| 2. A leftover lock on Git's note of GitHub's `main` ends in `gave up` | Fix, task 1 | Goes away with the same change, tried on one machine. No test of its own |
| 3. A local tag is pushed | Fix, task 1 | Small, and in the same file |
| 4. A mirror clone ends in `gave up` | Fix, task 1 | Goes away with the same change, tried on one machine. No test of its own |
| New. With `push.recurseSubmodules` set to `only`, `claim` says it has a task that GitHub has no record of | Fix, task 1 | Two agents can get the same task. The judge of this plan found it, on main too |
| 5. A clock that answers bit by bit keeps a command past 90 seconds | Drop | Nothing is added |
| 6. `finish` crashes on a record that the commands never write | Drop | Harmless |
| 7. A run that sleeps for two hours in the middle of a claim can rewrite its own record | Drop | No task gets two open claims |
| 8. Thousands of signs of life slow a takeover | Drop | The race has one |
| 9 to 26. Gaps in the tests on one machine | Drop | The commands they're about were approved. Bug 19, a forced push that a test misses, would show in the race as a rewritten history |
