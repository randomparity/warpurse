# Task specs

The finish line is in [plan.md](plan.md). What isn't mentioned here stays as in [epic 7's spec](../epic-7/tasks.md) and [epic 8's](../epic-8/tasks.md).

## Task 1: the launcher

**Delivers:** `warpurse/run.py`, `tests/test_run_refused.py`, the README's changes, and one line in `specs/epic-3/tasks.md`. No other file changes, and `warpurse/__main__.py` least of all.

### What changes

**A run that no model answered costs nothing.** When an agent with an amount has ended by itself, the launcher calls `spent` with 0 cents if the object that holds the cost (epic 8's spec says which one) has all of these:

- `total_cost_usd` is the number 0
- `subtype` is `success`. A crash has another one, and may report zero although money was spent
- `modelUsage` is there and is an empty object
- `usage` is there, and its `input_tokens`, `output_tokens`, `cache_creation_input_tokens` and `cache_read_input_tokens` are all the number 0. An answer that breaks off halfway leaves tokens here, and no cost
- If the output is a list, no other message of the type `result` in it has a cost other than 0

Any other cost that isn't above zero is treated as before: nothing is called, and the whole amount stays charged. Claude Code calls a refused run a `success` with `is_error` true, and ends with code 1.

**A sign after a nap.** The next sign is due 15 minutes after the start of the one before, by the clock that never jumps (`time.monotonic`) or by the ordinary clock (`time.time`). One of them is enough. The ordinary clock counts the time a machine sleeps, on Linux and macOS. An ordinary clock that's set back changes nothing, and one that's set forward costs one extra sign.

### The test

It uses the shared stand-ins of `tests/test_run.py` and `tests/test_run_money.py`. To move the ordinary clock it replaces `time.time` in the running launcher.

| | What happens | Right answer |
| --- | --- | --- |
| A | An agent with the epic's whole budget as its amount is refused before any answer, with Claude Code's own output for that. In another run the output is a list of messages. Afterwards another agent claims a second task that needs the whole budget | 0 cents are written down, the output is unchanged, nothing is on stderr, and the code is the agent's own, 1. The second claim is accepted |
| B | A cost of 0 with `error_during_execution` and no model used, with a model used, without `modelUsage`, and with `modelUsage` as `null` or a list. The same as in A, but with 50,000 input tokens in `usage`, and without `usage`. A list with a result of 2.20 and then one of 0. A cost of `"0"` and of `false` | No spent record, and `no cost, so the whole amount stays charged` |
| C | The same refused run for a claim without an amount | No spent record |
| D | The ordinary clock jumps 20 minutes ahead while an agent runs, with the real interval of 15 minutes | One more sign lands within 10 seconds, and no other in the 10 after that |
| E | The ordinary clock is set back by an hour, with the interval shortened to 3 seconds | Signs land at the usual interval, no more and no fewer |

**Before the change,** A and D have to fail, and B, C and E pass.

**Wrong versions it must catch.** The judge settles this list before the change is written:

| | Wrong version | Case |
| --- | --- | --- |
| 1 | A refused run leaves the amount charged, in either form of the output | A |
| 2 | A crash that reports zero is written down as 0 | B |
| 3 | Zero is taken without looking at `modelUsage`, `usage` or the other results in a list, or when one of the first two is missing | B |
| 4 | The output or the exit code changes, or a claim without an amount gets a spent record | A and C |
| 5 | After a jump ahead, the sign waits for the rest of the interval | D |
| 6 | After a jump ahead, it sends a sign again and again | D |
| 7 | It goes by the ordinary clock alone, so a clock that's set back stops the signs | E |

### What the README says

- **The example commands** start with `python3 -I`, with half a sentence on why.
- **The records clone** is for Warpurse alone: a fresh `git clone` with Git's usual settings, in which nobody works, fetches or commits by hand while agents run, apart from adding tasks and budgets as described. Git needs a name, an email and a way to push without asking.
- **When a run goes wrong,** a new short part:
  - Refused before the first answer, for example without a sign-in: nothing is charged. The task can be claimed again an hour after the last sign.
  - A mistyped option, or a prompt that starts with a hyphen: the whole amount stays charged. If nothing was spent, `spent` with `--cents 0` frees it. The README gives the full command.
  - Don't start the launcher again for the same claim. It's refused, and holds the task for longer. Claim again after the hour.
- **"It has only been tried on Linux"** becomes: tried on Linux, and once on a Mac with one agent.
- **Known bugs:** a link to this repo's open issues with the label `bug`.
- "Without a cost, for example after a crash, the whole amount stays charged" stays true and stays.

**In epic 3's spec,** "a live agent can miss three in a row and keep its task" becomes two.

### What the second judge also checks

- The thirteen test files of today are unchanged, and all fourteen pass.
- `warpurse/__main__.py` is byte for byte main's.
- The README's commands work as written, from a folder with a file `json.py` in it and with `PYTHONPATH=:/x`.
- **Finish line 2:** `claude` 2.1.358 under the launcher, in an environment made from scratch with an empty home folder: once without a key, and with a made-up key against a stand-in that answers 401, 429 and 400 at once, 401 after two paid answers, and one answer that breaks off with an `error` event after `message_start` and some text. No request may reach a real model.
- **Finish line 3:** the new `run.py` in a copy of `claude/project-thread-lvg07t` at a0059c6, with `REHEARSE=real python3 -m unittest tests.test_play_money`. Nothing is pushed to that branch.

## Task 2: the list

**Starts when** task 1 has passed. It has no test, because it changes no code: the judge of task 1's change reads the issues before they're filed.

One issue for each row under "Kept" in [bugs.md](bugs.md), with the label `bug`, and `suspected` where the row says so. Each holds what happens, who would meet it, the way around it and how to show it. No issue holds money, minutes or anything about the owner's machines.

## Defined, but left off the lists

A judge can file these as bugs, but they don't hold a task:

- An agent that changes its own output so that it looks refused. The limit isn't made for an agent that works against it.
- A price table of the owner's that says a model costs 0. The amount stays charged, as today.
- A task that's refused, claimed and refused again. Nothing counts the tries yet.
- Windows.
