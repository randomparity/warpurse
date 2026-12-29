# Leftovers

Every item in epic 4's [result file](https://github.com/randomparity/warpurse/blob/main/specs/epic-4/result.json), with one mark. **Drop** means dropped from this epic only: the item stays filed.

## What epic 4 left

| Item | Mark | Why |
| --- | --- | --- |
| `takeover` | Reuse | The races prove it |
| `github-clock` | Reuse | Proven that it can be read. `claim` runs with it on GitHub for the first time |
| `git-settings` | Reuse | It's how the raced version reaches GitHub. Undone if it fails a race |
| `race-program` | Reuse | Approved on one machine, and it has never run on GitHub |
| `race-test`, `command-spec` | Reuse | Unchanged |
| `alive`, `finish` | Reuse | In the raced version, but the races don't run them |
| `final-proof` | Redo | Never started. It's this whole epic |
| `pull-request` | Drop | The owner decides once the races are counted |

## Five bugs that task 3 caused

Epic 4's report says four, and its result file lists five: the judge named the fifth while settling the test's list. Task 3 was the one round of fixes that the charter allows for task 1's bugs. So these are filed and the work goes on, unless one loses data, opens a security hole or breaks the finish line.

| Bug | Mark | Why |
| --- | --- | --- |
| 1. With origin in the old file `.git/remotes/origin` and two different address shortcuts, the record goes to the fetch address, which can be another repo | Drop | Two agents can both be told that they have one task, which main's `claim` gets right in the same setup. The race's clones keep origin in their settings, so it can't break the finish line, and no record is lost. It has to be settled before these commands reach main |
| 2. With two addresses in that file, only the first gets the push | Drop | The race's clones have one address, in their settings |
| 3. A damaged note of GitHub's `main` makes every command give up | Drop | Nothing is claimed. The race's clones are new |
| 4. A leftover lock on that note, with one unusual setting, costs 20 seconds | Drop | The command still succeeds |
| 5. The user's own `git push --mirror` publishes that note | Drop | It holds only the place of GitHub's `main` |

## Five bugs that were on main

| Bug | Mark | Why |
| --- | --- | --- |
| `push.recurseSubmodules` at `only`, and `push.followTags` | Reuse | Fixed on main by pull request 3, and in the raced version |
| An unusual fetch setting moves local `main` off unpushed work | Drop | Fixed only on the branch. It can lose work, so it's listed as an exception in the plan |
| A leftover lock, and a mirror clone, end in `gave up` | Drop | Fixed only on the branch. Nothing is claimed |

## Everything else that's open

| Bugs | Mark | Why |
| --- | --- | --- |
| Epic 4's 6: a command can add GitHub's tags to the clone | Drop | Harmless |
| Epic 4's 7, 8 and 11: what the race program misses | Drop | The judge checks these by hand in each race |
| Epic 4's 9 and 10: odd times and extra fields pass the counter | Drop | The judge reads the new records themselves |
| Epic 4's 12 to 22: gaps in tests | Drop | The commands and the program were approved |
| Epic 2's 7: a claim without a time passes | Reuse | The new race's counter catches it. Main's doesn't |
| Epic 3's 5 to 26, epic 2's 2, 4, 6 and 8 to 10 | Drop | As epic 4 marked them |
| Pull request 3's: two clones that push to different addresses can both be told that they have one task | Drop | Also in the raced version. It breaks the outcome for such clones, but all eight machines push to one address. It has to be fixed before a real project uses forks |
| Pull request 3's: `push.gpgSign` makes a server without signed pushes refuse every claim. A Git older than 2.7.0 may fail | Drop | Nothing is claimed |
| Epic 1's `setup`, `probes` and `race-harness` | Reuse | The public scratch repo's gate and workflow are the same as on the branch, checked December 29, 2026. The keys and the private repo can't be checked without a race |
| Epic 1's merging, money and check 2 | Drop | Not in this epic |
