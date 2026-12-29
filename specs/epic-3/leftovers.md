# Leftovers

Every item that epics 1 and 2 left behind, with one mark. **Drop** means dropped from this epic only.

## Epic 2’s known bugs

| Bug | Mark | Why |
| --- | --- | --- |
| 1. A leftover `index.lock` stops the command | Fix, task 1 | The command stops using the clone’s index |
| 2. What a stopped git had printed is lost | Drop | It only makes a failure harder to read |
| 3. A wrong folder can lose unpushed work | Fix, task 1 | It loses data. Shown again on December 28, 2026 |
| 4. A broken clone ends in `gave up` | Drop | Safe, only slow |
| 5. A sparse clone can say `no such task` | Fix, task 1 | The command stops reading the clone’s files |
| 6. On GitHub, a file added outside the toy project isn’t flagged | Drop | Several machines write their notes there. The test on one machine does flag it |
| 7. A claim record without the time passes | Fix for the new race, task 5 | The time now decides when a claim ends. That race is on the epic’s branch, so `count.py` on main keeps the bug |
| 8. One test case fails with a misleading message | Drop | It still fails |
| 9. No test has a push hang | Drop | A judge tried it by hand |
| 10. The printed lists leave out one toy project | Drop | The new race has only one |

## Epic 1’s leftovers

| Item | Mark | Why |
| --- | --- | --- |
| `setup` | Reuse | The scratch repo’s gate and workflows are the same as on the branch, checked December 28, 2026. The private one can’t be checked from here. Its last race ran that day |
| `probes` | Reuse | The answers stand and aren’t run again |
| `race-harness` | Reuse | Epic 2 cut it down and ran it four times. Task 5 adds a race |
| `contract` | Redo | `beat` becomes `alive`. `finish` loses `--spent` and `--pull`, which belong to money and merging. `batch` is dropped |
| `checks-1-to-3` | Redo | Check 1 is met. Check 3 is written again in tasks 2 to 5, without its charge and its limit of two tries. Check 2 is dropped with money |
| `checks-4-to-8` | Drop | Merging isn’t in this epic |
| `claim-step` | Reuse | Epic 2 built it. Tasks 1, 3 and 4 change it |

## Epic 1’s open gaps

| Gap | Mark | Where |
| --- | --- | --- |
| 1. `finish` always refuses | Redo | Task 3, wrong version 1 |
| 2. `finish` records nothing spent | Drop | No money |
| 3. A finished claim is later ended as silent | Redo | Task 3, wrong version 10, and task 4, wrong version 7 |
| 4. A finished task can be claimed again | Redo | Task 3, wrong version 10 |
| 5. Finished claims count as no money used | Drop | No money |
| 6. A claim can be both finished and ended | Redo | Task 3, wrong version 7, and task 4, wrong version 7 |
| 7. `closed`, `clock` and `busy` aren’t defined | Redo | All three stay out. The refusals are `taken`, `finished` and `ended`, and the tables give their order |
| 8. `finish` and `beat` past the silent limit | Redo | Both work until another agent takes the task |
| 9. Success output, retries and recognising its own claim | Redo | Defined for all three commands |

## What epic 2 left for this epic

| Item | Where |
| --- | --- |
| A claim that arrived after its command died | Task 4, case D |
| A push that arrives after the command gave up | The same case |
