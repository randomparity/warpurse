# Epic 1's leftovers

Every item in epic 1's result file, with one mark. **Dropped** means dropped from this epic. The item stays in [epic 1's result file](../epic-1/result.json) for the epic that needs it.

## Leftovers

| Item | Status in epic 1 | Mark | Why |
| --- | --- | --- | --- |
| `setup`: scripts, gate, two workflows | Proven | Reuse | The scratch repo still exists with the same gate and workflows, checked December 28, 2026. The private one can't be checked from here. Its last race ran at 19:14 UTC that day |
| `probes`: who can move main | Proven | Reuse | The answers stand and aren't run again. The races need two of them: the batch key works, and only main's workflow gets the keys |
| `race-harness`: starts machines at the same second | Unproven | Reuse | It ran on GitHub in epic 1. Task 1 cuts it down to one race, and its first race on GitHub proves it with a real command |
| `contract`: commands and records | Unproven | Redo | Only `claim` is kept, and it's written again with every answer defined. `beat`, `finish` and `batch` are dropped |
| `checks-1-to-3` | Unproven | Redo | Only check 1 is kept, and its counting is written again. Checks 2 and 3 are dropped with money and silent runs |
| `checks-4-to-8` | Unproven | Drop | Merging isn't in this epic |
| `claim-step` | Not started | Redo | It's built from nothing in tasks 1 and 2, for one task without money |

## Open gaps

| Gap | Mark | Why |
| --- | --- | --- |
| 1. `finish` always refuses | Drop | There's no `finish` command here |
| 2. `finish` records nothing spent | Drop | No `finish` and no money |
| 3. A finished claim is later ended as silent | Drop | Nothing ends a claim here |
| 4. A finished task can be claimed again | Drop | Nothing finishes a task here. The rule that any claim record keeps a task taken also stops this, but no test shows it |
| 5. Finished claims count as no money used | Drop | No money |
| 6. A claim can be both finished and ended | Drop | Neither exists here |
| 7. `closed`, `clock` and `busy` aren't defined | Redo | All three words go. `taken` is the only refusal, so there's no order to settle |
| 8. `finish` and `beat` past the silent limit | Drop | No silent limit, `finish` or `beat` |
| 9. Success output, retries and recognising its own claim | Redo | Defined for `claim` in [tasks.md](tasks.md) and tested in task 2. The part about `finish` and `beat` is dropped |
