# Task specs

The finish line is in [plan.md](plan.md). What isn't mentioned here stays as in [epic 3's spec](../epic-3/tasks.md) and [epic 7's](../epic-7/tasks.md).

## Records

New in the records repo. Money is a whole number of cents, zero or more. Costs are rounded up to a cent.

| File | Holds | Written by |
| --- | --- | --- |
| `P/E/epic.json` | `cents`: the epic's budget. Without this file the epic has no budget, and every command works as today | The owner |
| `P/E/T/task.json` | Now also `cents`: the amount for one claim | Whoever adds the task |
| `claimed-TOKEN.json` | Now also `cents`: the amount set aside, if the epic has a budget | `claim` |
| `started-TOKEN.json` | `at` and `by`, a random word that each `start` command makes once | `start` |
| `spent-TOKEN.json` | `at` and `cents`: what the agent reports it cost | `spent` |

**Used** is the sum over every claim in the epic, whatever became of it: its spent record's cents, or else its claimed record's.

## Task 1: the commands

**Delivers:** `warpurse/__main__.py` and `tests/test_money.py`. The eleven test files and `tests/records.py` don't change. `plant` there turns every number into a time, so the new test plants cents itself.

- **`claim`**, in an epic with a budget: where it would push today, it first checks the money, in the same look. If used plus this task's cents is more than the budget, it answers `{"refused": "budget"}` with code 3 and pushes nothing. Otherwise its claimed record holds the task's cents. If any amount it needs is missing or isn't a whole number of cents, it answers `{"error": "unreadable budget"}` with code 1. Every earlier answer, such as `taken` and `finished`, comes first.
- **`alive`** adds `"cents"` to its answer `{"alive": TOKEN}` when the claim has an amount.
- **`start --claim TOKEN`** lets one launcher begin. The first row that fits decides:

| `start` | Answer | Exit code |
| --- | --- | --- |
| No claimed record for TOKEN in this task | `{"error": "no such claim"}` | 1 |
| The claim has ended, or is finished | `{"refused": "ended"}`, or `"finished"` | 3 |
| Its cost is already written down, so its amount may be somebody else's by now | `{"refused": "spent"}` | 3 |
| This command's own started record is there | `{"started": TOKEN}` | 0 |
| Another started record is there | `{"refused": "started"}` | 3 |
| None of these | It pushes the record: `{"started": TOKEN}` | 0 |

- **`spent --claim TOKEN --cents N`** writes the cost down once, also for a claim that has ended or is finished. N is a whole number, zero or more. Anything else is a usage error with code 2:

| `spent` | Answer | Exit code |
| --- | --- | --- |
| No claimed record for TOKEN in this task | `{"error": "no such claim"}` | 1 |
| A spent record is there with the same cents | `{"spent": TOKEN}` | 0 |
| One is there with other cents | `{"refused": "spent"}` | 3 |
| None of these | It pushes the record: `{"spent": TOKEN}` | 0 |

Neither new record is a sign of life. Tries, lost replies and the 90 seconds are as for the other commands.

**The test** uses a records repo on one machine:

| | What happens | Right answer |
| --- | --- | --- |
| A | Twelve claims at once for twelve tasks of 100 in an epic of 500, each held until all have looked | Five get theirs, seven `budget`, and the records hold five amounts |
| B | One claim each has spent less, has spent more, has ended without a cost, is finished without a cost, and is open. Then a claim that just fits, and one that's a cent too much. The amounts are chosen so that no two mistakes cancel out, and the claim that just fits loses its reply after its record arrived | The first gets it, with one record. The second is refused |
| C | A silent task is taken over with room for exactly its amount, beside a full epic whose name starts the same and a full epic of the same name in another project. In another epic there's no room | The claim, with both amounts counted. In the other `budget`, and the silent claim hasn't ended |
| D | An amount is missing, negative, a fraction, text, or `true`, in the epic, the task, another task's claim or a cost | `unreadable budget`, and nothing added |
| E | An epic without a budget, whose tasks have amounts. Then `alive` there and in an epic with a budget, once with a lost reply | The claim, with no amount. `alive` answers with the claim's cents in the second epic only |
| F | Two `start` commands at once. Then a `start` whose reply is lost, and one for an ended claim | One is started and the other refused. The lost one is started with one record. `ended` |
| G | `spent` for an open, an ended and a finished claim, then again with the same and with other cents | Written down once each, then `spent`, then refused |

**Wrong versions it must catch.** The judge settles this list before the change is written:

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It checks the money once, and pushes again without a new check after it was turned away | A |
| 2 | It counts only open claims, or gives back the amount of a claim that ended or finished without a cost | B and C |
| 3 | It counts the amount although the cost is known, in either direction | B |
| 4 | It refuses what just fits, or accepts a cent too much | B |
| 5 | It ends the silent claim although there's no money for the new one | C |
| 6 | It takes an amount that it can't read as zero, or as no limit | D |
| 7 | It counts only its own task, or another epic too | A and C |
| 8 | Two launchers can start for one claim, or a lost reply blocks the only one | F |
| 9 | A cost can be written twice or changed, or not for a claim that has ended | G |
| 10 | `alive` leaves out the amount of a claim that has one, or adds one to a claim that has none | E |
| 11 | After a lost reply, a claim counts its own amount against itself and answers `budget` | B |

## Task 2: the launcher

**Starts when** task 1 has passed. **Delivers:** `warpurse/run.py`, `tests/test_run_money.py` and the README's changes.

Nothing changes for a claim without an amount. When the first sign's answer holds `cents`, the launcher does this before it starts the agent:

1. **It checks the command.** Its first word has to be a program called `claude`, and `-p` or `--print` has to be among the others. None of these may be: `--max-budget-usd`, `--output-format`, `--input-format`, `--resume`, `-r`, `--continue`, `-c`, `--from-pr`, `--teleport`, `--bg`, `--background`, `--cloud`, `--remote`, `--environment`, in any spelling with `=`, and no short options written together, such as `-pc`. The limit, in step 3, has to be at least one cent. Otherwise it prints `{"error": "can't limit this command"}`, starts nothing and returns 1. If `claude` can't be found, it prints `{"error": "can't start the command"}` and returns 1.
2. **It calls `start`.** If that isn't accepted, it prints the answer, starts nothing and returns 3 for a refusal, or 1.
3. **It adds two options** right after `claude`: `--max-budget-usd` with the limit, which is the amount times nine, divided by ten and rounded down, in whole cents, and `--output-format json`.

When the agent has ended by itself, whatever its code, the launcher prints the agent's output unchanged on its own stdout, reads the cost from it, and calls `spent`. It gives that call the same 120 seconds as a sign.

- **The cost:** the output is one JSON object, or a list of messages when Claude Code is set to be verbose. The cost is `total_cost_usd` of the object, or of the last message in the list whose `type` is `result`. It has to be a number above zero, because a crashed session may report zero. It's read as the decimal number that's written there and rounded up to a cent, so 2.2 is 220 and not 221.
- **No such number:** it calls nothing and prints `{"error": "no cost, so the whole amount stays charged"}` to stderr.
- **`spent` isn't accepted:** it prints the answer to stderr. The cost can still be written by hand with `spent`.
- **The launcher stopped the agent:** it prints what output there is and calls nothing.
- **Signals:** before the agent has started they work as in epic 7, and nothing starts. If `start` was already accepted, the amount stays charged. After the agent has ended they don't stop `spent`.
- **The exit code** is the agent's own whenever it ended by itself.

While the agent runs, everything in epic 7's table still holds: the signs, and stopping when told `ended`. The launcher doesn't wait for a process that the agent left behind, however long the output is.

A cost of a resumed conversation includes the earlier one, and of two limits the last one counts. That's why those options are barred.

**The test** uses a program called `claude` that writes down its options and prints a result as Claude Code does. No case needs Claude Code itself.

| | What happens | Right answer |
| --- | --- | --- |
| A | An agent with an amount of 250 works for three intervals, prints 200,000 characters with a cost of 1.231, and leaves a process behind that holds its output open. A second one prints a list with a cost of 2.2, says that its budget is reached, and ends with code 1 | Each got `2.25` and `json`. There's a sign for each interval, and the launcher ends with the agent. The records say 124 and 220, the output is unchanged, and the codes are 0 and 1 |
| B | Each barred option, `-pc`, a command without `-p`, another program, and an amount of 1 cent. In another run `claude` isn't installed | `can't limit this command`, or `can't start the command`. Nothing started, and no started record |
| C | The launcher is started twice for one claim, at once and afterwards | One agent runs, and the others are refused |
| D | The agent is killed by force. It prints something that isn't JSON, or a cost that is missing, zero, negative or not a number | No spent record, and the agent's own code |
| E | A claim without an amount, with another program | As today: no options added, no started record, no spent record |
| F | The clock stops answering before `start`, and in another run before `spent` | No agent starts, with code 1. The agent's code, and no spent record |
| G | The claim is ended while an agent with an amount runs | The agent is stopped, `ended`, code 3, no spent record |

**Wrong versions it must catch:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | The agent gets the whole amount, no limit, or a limit that the caller's own option replaces | A and B |
| 2 | An agent starts that can't be limited | B |
| 3 | An agent starts before `start` was accepted, or two for one claim | C and F |
| 4 | The cost is rounded down, or a cost that can't be read is written as zero | A and D |
| 5 | A cost isn't written down when the agent ended with an error | A |
| 6 | The agent's output or exit code gets lost | A, D and F |
| 7 | A claim without an amount is treated differently from today | E |
| 8 | With an amount, it sends no signs while the agent runs, hangs on its output, or leaves an agent running that was told `ended` | A and G |

**What the README says:** how to give an epic a budget and a task its amount, in one example. That it needs Claude Code 2.1.217 or newer. What stays open, from the plan's list, instead of today's "holding to a budget". That a stop can leave work uncommitted, so agents should commit often. That the agent's output becomes JSON and appears only at the end. And which options are barred, or a link to this spec.

## Task 3: the programs that play both runs

**Starts when** task 2 has passed. **Delivers:** a mode `money` in the race program on `claude/project-thread-lvg07t`, the stand-in for the model, the command for the real agent, and one test. None of it is in the pull request.

The mode plays the plan's seven steps and prints every command, answer, exit code and GitHub's time, and at the end every record in full and each commit in the toy project with its files. It installs Claude Code at the fixed version from npm's registry, and gives it a made-up key, an empty home folder and only the stand-in's address. The stand-in's answers are set so that both ranges of cost in the plan hold. It gives no verdict. The command for the real agent prints the same facts, and takes the owner's own Claude Code as it is.

**The test** rehearses both on one machine, against a local records repo, with a small program in place of Claude Code. It has to end as the plan says.

**Wrong versions it must catch:**

| | Wrong version |
| --- | --- |
| 1 | The machines claim one after another in step 1 or 6, and not at the same moment |
| 2 | The log leaves out an answer, an exit code, a commit or a record |
| 3 | On a machine that crashes, the launcher or the agent is left running |
| 4 | A request can reach a real model from GitHub's machines, or a real key is used there |

## Defined, but left off the lists

A judge can file these as bugs, but they don't hold a task:

- Claude Code guesses the price of a model it doesn't know.
- An agent that starts other agents with a command of its own. Their cost isn't counted.
- Somebody who changes a budget or an amount by hand while agents work.
- A launcher that gives up at `start` after its record arrived. That claim can't be started any more, and its amount stays charged.
- The agent's output appears only when it ends.
- Windows.
