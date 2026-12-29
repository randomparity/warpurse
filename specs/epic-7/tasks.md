# Task specs

The finish line is in [plan.md](plan.md). What `claim`, `alive` and `finish` do is in [epic 3's spec](../epic-3/tasks.md), unchanged.

## Task 1: the launcher

**Delivers:** `warpurse/run.py`, `tests/test_run.py` and the README's section. No other file changes.

```
python3 WARPURSE/warpurse/run.py --records DIR --project P --epic E --task T --claim TOKEN -- COMMAND...
```

WARPURSE is a clone of this repo. The command works from any folder, because an agent usually starts in its own project's. The options are `alive`'s. TOKEN is what `claim` printed. COMMAND is whatever starts the agent, with its own options.

### What it does

1. It sends one sign of life. The agent starts only if that sign was accepted.
2. It starts COMMAND in the caller's folder, with the caller's environment, input, output and terminal.
3. While COMMAND runs, it sends a sign every 15 minutes, counted from the start of the one before. Each sign runs the `alive` command that lies beside `run.py`, whatever files are in the caller's folder, and out of reach of the terminal's Ctrl-C. DIR is resolved once, at the start. A sign without a clear answer after 120 seconds is stopped and counts as missed.
4. When COMMAND ends, it sends no more signs. If a sign is under way at that moment, the launcher waits for it.

It writes to stderr only, and nothing while the agent runs, because the terminal is the agent's.

| What happens | What the launcher does | Its exit code |
| --- | --- | --- |
| The first sign isn't accepted | It prints `alive`'s answer, or `{"error": "gave up"}` if there was none, and starts nothing | 3 if it was refused, or 1 |
| It gets SIGTERM, SIGHUP or Ctrl-C before the agent has started | It starts nothing | 128 plus the signal |
| COMMAND can't be started | It prints `{"error": "can't start the command"}` | 1 |
| COMMAND ends, or is killed, even if a sign under way is then told `ended` | Nothing more. It doesn't stop what COMMAND left behind | COMMAND's own, or 128 plus the signal that killed it |
| A sign is told `ended` | It stops the agent, then prints `{"refused": "ended"}` | 3 |
| A sign is told `finished` | It sends no more signs, and the agent carries on | As when COMMAND ends |
| A sign has any other answer, or none | The agent carries on, and the next sign comes at its usual time | |
| The launcher gets SIGTERM, or SIGHUP unless that was ignored from the start, as under `nohup` | It stops the agent | As when COMMAND ends |
| Ctrl-C in the terminal | The agent gets it as if there were no launcher, and the launcher carries on | |

**Stopping the agent** means COMMAND and every process under it, including those in a session of their own. They get SIGTERM, and SIGKILL if they're still there 30 seconds later. A process that has cut itself loose from COMMAND before that isn't found.

**Out of its reach:** if the launcher itself is killed by force, the agent works on without signs.

### The test

It runs the launcher on one machine, with the shared records repo and clock of the other tests. It sets the interval and the 30 seconds to about 2 seconds in the running program. The launcher has no option for that.

| | What happens | Right answer |
| --- | --- | --- |
| A | The launcher starts in a folder that holds a broken `secrets.py` and an empty `warpurse` package. The test first reads that the interval is 900 seconds. The agent reads a line from its input, prints it, works for three intervals and ends with code 5 | The first sign lands before the agent starts, then one lands for each interval, and none after the end. Stdout holds the agent's line alone, and the code is 5 |
| B | Launcher and agent are frozen, another agent takes the task, and they wake up. This agent ignores SIGTERM, and has started a process in a session of its own | Both processes are gone, and the code is 3 |
| C | The claim has ended before the start. Or the clock never answers | The agent never starts. The code is 3, or 1 |
| D | The agent calls `finish` and works on for three intervals | It ends by itself with its own code. No sign lands after the finish |
| E | The clock stops answering for one sign and then answers again | The agent isn't disturbed, and a later sign lands |
| F | The launcher gets SIGTERM, and in another run SIGHUP | The agent and the process it started, which ignores SIGTERM, are gone |
| G | The agent is killed by force. In another run, the agent and the launcher are | No sign lands afterwards. In the first run the code is 137 |
| H | The launcher runs in a terminal. The agent reads a line from it, gets Ctrl-C, and reads another line after the next sign | The agent gets both lines and the Ctrl-C, and ends with its own code |

**Wrong versions it must catch.** The judge settles this list before the change is written:

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It starts the agent before a sign was accepted, or without one | A and C |
| 2 | It sends no signs while the agent runs, or two or more for each interval, or its own interval isn't 15 minutes | A |
| 3 | It keeps sending after the agent has ended or was killed, or something it left behind does | A and G |
| 4 | Told `ended`, it leaves the agent running, or a process that the agent started | B |
| 5 | It stops the agent because one sign failed, or sends no more after that | E |
| 6 | Told `finished`, it stops the agent or keeps sending | D |
| 7 | The agent's input, output or exit code gets lost, or the launcher adds words to stdout | A |
| 8 | Asked to stop, it leaves the agent or a process that the agent started | F |
| 9 | The agent can't read from the terminal, or Ctrl-C doesn't reach it, or it ends the launcher | H |
| 10 | A file in the caller's folder replaces the command or a Python module | A |

Every earlier test still passes, and `warpurse/__main__.py` is unchanged.

### What the README says

- How to start an agent with the launcher, in one example that starts in another project's folder.
- The six limits listed in the plan under "Could a real project use the commands afterwards?", instead of today's sentence that nothing calls `alive`.
- As today: Git 2.29 or newer, and the time from github.com.

## Task 2: the program that plays the run

**Starts when** task 1 has passed. **Delivers:** a new mode, `hour`, in the race program on `claude/project-thread-lvg07t`, and its test. It isn't in the pull request.

It plays the timetable in the plan and prints what happened. For every step it prints GitHub's time, the command, its answer and its exit code. For every launcher it prints its exit code, and which of the agent's processes were left 3 minutes after waking. At the end it prints each commit in the toy project with its files, and every record in full. It gives no verdict.

**The test** rehearses the whole run on one machine against a local records repo, with a clock that runs twenty times as fast and an interval shortened to match, so it takes about 4 minutes. The rehearsal has to end as the plan's table says. The test also checks which processes run or are frozen after minute 5, and the interval, clock and limit that the mode would use on GitHub.

**Wrong versions it must catch.** The judge settles this list before the change is written:

| | Wrong version |
| --- | --- |
| 1 | On a machine that crashes, the launcher or the agent is left running |
| 2 | On a machine that's frozen, only the launcher or only the agent is |
| 3 | The other agent skips one of the twelve tasks in any of its rounds |
| 4 | The log leaves out an answer, an exit code, a commit or a record |
| 5 | On GitHub, it would run with a shortened interval, another clock or a changed limit |
| 6 | The program itself stops the agents that woke up, or checks processes that never ran |

## Final proof

One run on GitHub, as in the plan. The judge also checks that the launcher that ran and the one in the pull request are the same file, by Git's own hash, and that both command files are the same as on main. After the merge the check is made again on main.

## Defined, but left off the lists

A judge can file these as bugs, but they don't hold a task:

- Two launchers for one claim at the same time. Both send signs, and nothing tells them apart.
- A suspended agent, after Ctrl-Z. Its launcher is suspended with it, so the signs stop too.
- An agent whose command returns at once and works on in the background. The launcher sees it end.
- Windows.
