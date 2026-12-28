# Task specs

Both tasks build one command. The finish line is in [plan.md](plan.md).

## The claim command

`python3 -m warpurse claim --records DIR --project P --epic E --task T --agent NAME`

- **DIR** is a clone of the records repo that only this run uses, and its origin may be pushed to. The command throws away anything in it that isn't on GitHub.
- **P, E, T and NAME** hold lowercase letters, digits and hyphens, and at least one character.
- **Output:** the last line of stdout is one JSON object, except for a usage message. Everything git says goes to stderr.
- **Tools:** Python's standard library and git. It never forces a push.

### Records

All on the records repo's `main`. A record is added once and never changed or removed.

| File | Holds |
| --- | --- |
| `P/E/T/task.json` | Its presence means the task exists. The command doesn't read what's inside |
| `P/E/T/claimed-TOKEN.json` | `at`, the time in UTC, for information only, and `agent`, the NAME |

**TOKEN** has at least 12 lowercase letters and digits from the system's secure random source. The command makes it once when it starts and keeps it for all its tries. Two runs may use the same NAME, so a run recognises its own record only by its TOKEN.

### Every answer

"A look" means fetching GitHub's `main` after the command started.

| Answer | Exit code | When |
| --- | --- | --- |
| `{"claim": TOKEN}` | 0 | GitHub accepted the push of this run's own record, or a look finds that record there |
| `{"refused": "taken"}` | 3 | A look finds another run's claim record for this task and none of its own |
| `{"error": "no such task"}` | 1 | A look finds no `task.json` for this task |
| `{"error": "gave up", "claim": TOKEN}` | 1 | It couldn't reach one of the answers above. Its claim may or may not stand, so nobody may start work on it |
| Usage message, no JSON | 2 | An option is missing or malformed. Nothing is touched |

`taken` is the only refusal, so no two refusals can apply at once. "No such task" is decided first, then its own record, then another run's.

**Any claim record keeps the task taken,** whatever else is in the folder. Later epics decide when a claim ends.

### What it does

1. It looks, and makes the clone the same as GitHub's `main`.
2. If the look gives an answer, it stops there.
3. It commits its claim record and nothing else, and pushes.
4. If GitHub accepts the push, it answers with the claim.
5. If git reports the push of `main` as `[rejected]` or `[remote rejected]`, whatever reason it gives, the push was turned away. The command waits up to a second, chosen at random, and starts again at step 1.
6. If anything else goes wrong, including a failed fetch, a failed commit or a push with neither answer, task 1's version gives up at once. Task 2's version waits up to a second and starts again at step 1.
7. After 90 seconds it stops whatever git is doing and gives up.

## Task 1: claim a free task

**Delivers:** the command above, for when GitHub answers. Anything in step 6 ends in `gave up` at once.

**It also cuts the race program down to this one race:** epic 1's program keeps its eight machines, shared start time and printed evidence. Its counting is written again to the finish line. The log also gets each machine's start time. The same counting code judges the test below and the race on GitHub. The task changes only what check 1 uses, and removes epic 1's tests for checks 1 to 8 from this branch's quick checks.

**The test:** eight copies of the command start together on one machine, each with its own clone, and go for the free task `t1`. The setup makes every collision happen on purpose:

- **Names:** the eight copies use four names, two copies to each.
- **Neighbours already claimed:** `t10` in the same epic, `t1` in another epic and `t1` in another project.
- **Start:** no copy's first push goes through until all eight have reached theirs, or ten seconds have passed.
- **First push:** loses to an unrelated record that lands while the push is being received.
- **Second push:** loses to one that lands just before the push connects.

It passes when the finish line's points 2 to 4 hold and every record that ever landed is still there.

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | How it shows |
| --- | --- | --- |
| 1 | After a push is turned away, it pushes its claim again without fetching and checking that the task is still free | Several winners |
| 2 | It forces its pushes, from the first one or after the first refusal | An unrelated record that landed is gone |
| 3 | It says it has the claim when its push was turned away, or takes its own unpushed record for one on GitHub | More winners than records |
| 4 | It says `taken` because a push was turned away, without looking | Nobody wins |
| 5 | It gives up after one or two turned-away pushes | Nobody wins |
| 6 | It counts a claim in another folder as this task's: another task whose name starts the same, or the same task name in another epic or project | Nobody wins |
| 7 | The winner's record is missing, or its folder, token or `agent` differs from what the winner was given and printed | Winner and record don't match |
| 8 | It changes, renames or removes any record already on `main` | The history of `main` |
| 9 | It adds any file to `main` besides its one claim record | An extra file |
| 10 | A loser ends with anything but `taken` as its last line and exit code 3, or is still running after 100 seconds | Fewer than seven are told `taken` |
| 11 | It recognises its claim by agent name, or makes its token from the name | Two winners |

## Task 2: survive a lost reply

**Delivers:** the rest of step 6. The command never guesses after a lost reply. It looks again, with the same token. A git command that gets no answer in 20 seconds is stopped and counts as gone wrong. The task is done when both tests pass.

**The test** has four cases, with one copy of the command in each:

| | What happens | Right answer |
| --- | --- | --- |
| A | The claim arrives, and the connection drops before the reply | The claim, with one record |
| B | Another run's claim lands, and then the connection drops before this one arrives | `taken`, with only the other run's record |
| C | The connection drops before the claim arrives, and the task stays free | The claim, with one record |
| D | The repo's address accepts the connection and never answers | `gave up` within 100 seconds, with no record |

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | After a lost reply it finds its own record and says `taken` | A |
| 2 | After a lost reply it carries on with a new token | A |
| 3 | After a lost reply it stops with an error, without looking again | A and C |
| 4 | It says it has the claim after a lost reply without finding its record on GitHub, including when it finds only its own unpushed copy | B and C |
| 5 | It says `taken` after a lost reply without looking | A and C |
| 6 | It's still running after 100 seconds, or ends with anything but `gave up` with its token and exit code 1 | D |

## Final proof

No code changes. A race on GitHub is started, and again after each one ends, until three in a row pass on the version the judge approved in task 2. A judge counts from the public logs.

**If a race fails because the command broke its spec,** that version is out, however many races it won. The fix is the second try at the task it belongs to, and the row starts at zero on the new version once a judge has approved it.

**If a race fails though the command followed its spec,** for example because GitHub couldn't be reached, the same version may start one new row. If that happens again, the work stops and the owner gets one question.

## Defined, but left off both lists

A judge can file these as bugs, but they don't hold a task:

- **`no such task` and malformed options:** getting them wrong can't put two agents on one task.
- **The command itself is killed after its claim arrived:** the claim stands with nobody holding it. The epic for silent runs has to end such a claim.
- **A push that arrives after the command gave up:** the same, and the answer already says that the claim may stand.
- **A hostile agent:** anyone with the records key can write what they like.
- **The 20-second limit:** the 90-second limit still ends the run, and no task goes to two agents.
- **Trying again after one failed fetch:** getting it wrong ends in a safe `gave up`.
