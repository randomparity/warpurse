# Task specs

The finish line is in [plan.md](plan.md). What the commands do and answer is in [epic 3's spec](../epic-3/tasks.md), unchanged. The known bugs below are where the commands still fall short of it.

## Task 1: the commands for main

**Delivers:** one branch off main with changes to these files and no others.

| File | What it holds |
| --- | --- |
| `warpurse/__main__.py` | The commands of e87b693, with the options below. Nothing else changes |
| `tests/records.py`, `test_alive.py`, `test_finish.py`, `test_takeover.py` | As approved on the branch, byte for byte |
| `tests/test_claim_lost_reply.py` | The approved version, with its one planted time at the current time |
| `tests/test_claim_origin.py` | The new test |
| `tests/test_git_settings.py` | The approved test, with clone E, the local branch `gh/main`, and a first comment that names this spec |
| `tests/__init__.py` | Three more lines: a local clock, so that no test needs the internet |
| `README.md` | The section below |

`tests/test_git_setups.py` stays on the branch, because it tests the design that this epic leaves out. The second judge runs it once from there against the new commands. It has to pass.

### The options

| Call | Options | Why |
| --- | --- | --- |
| Fetch | `--refmap=+refs/heads/main:refs/remotes/origin/main` | Git notes where GitHub's `main` is, and moves no branch of the clone |
| Push | `--no-follow-tags --no-recurse-submodules` | As on main today |
| Push, given beside the settings that every Git call already gets, so that a failure is still reported as `git push failed`. No other call uses them | `-c remote.origin.fetch=refs/heads/main:refs/remotes/origin/main -c remote.origin.fetch=^refs/heads/main` | Git moves no branch of the clone after the push either. The second needs Git 2.29. Without the first, Git ignores the second when the clone stores GitHub's `main` under another name |

### The new test

Two agents go for one free task, one after the other.

- **The first agent's clone** has its origin in the old file `.git/remotes/origin`, behind a short address. `url.*.insteadOf` sends its fetches to a copy of the records repo, and `url.*.pushInsteadOf` sends its pushes to the records repo itself.
- **The second agent's clone** is an ordinary one.

**Right answer:** the first gets the claim, and its record is the only thing added to the records repo. Nothing is added to the copy. The second is told `taken`, and adds nothing.

**Wrong versions it must catch.** The judge settles this list before the change is written:

| | Wrong version |
| --- | --- |
| 1 | The record goes to the address that the clone fetches from, as in 631e8c4 |
| 2 | Both agents are told that they have the task |
| 3 | The first agent is refused, or gives up |
| 4 | The second agent gets any answer but `taken` |
| 5 | Anything else is added to either repo, such as the record in both |

### The test of unusual settings

It runs `claim`, `alive` and `finish` in a clone for each setting. Each clone has an unpushed commit on its local `main` and on its local branch `gh/main`, another branch checked out, and a tag that GitHub doesn't have. GitHub's `main` has moved on since.

| | The clone's setting |
| --- | --- |
| A | `remote.origin.fetch` is `+refs/heads/*:refs/heads/*` |
| B | The same without the `+` |
| C | `push.followTags` is on |
| D | `push.recurseSubmodules` is `only` |
| E, new | `remote.origin.fetch` is `refs/heads/*:refs/heads/gh/*` |

**Right answer,** after each command: it succeeds, GitHub has that command's one new record and nothing else new, and the clone's branches, tags and settings are as before.

**Wrong versions it must catch.** The first six are from epic 4's list, and the approved test already catches them:

| | Wrong version | Clone |
| --- | --- | --- |
| 1 | Its fetch moves local `main`, in any one of the three commands | A |
| 2 | Its push moves local `main`, in any one of the three commands | A |
| 3 | It moves local `main` and puts it back, or changes the settings file | A |
| 4 | It gives up instead of claiming | B |
| 5 | It pushes the tag | C |
| 6 | It says it succeeded though its record isn't on GitHub | D |
| 7, new | Its push moves the branch that the fetch setting maps `main` to, in any one of the three commands | E |

**Before the change,** the first judge runs both tests:

- The new test has to fail on 631e8c4 and pass on e87b693. Main's own `claim` passes it too, so it keeps the bug out rather than showing one that main has.
- The test of settings has to fail in clones A, B and E on e87b693 with main's two push options, and to pass in all five on 631e8c4.

**What the second judge also checks:**

- The files marked byte for byte are unchanged, the other tests differ only as the table says, and all ten test files pass.
- Nothing that works with main's `claim` today stops working, apart from what the plan names: a silent claim ends after 60 minutes, a claim gives up without the time from github.com unless the task doesn't exist or is finished, Git has to be 2.29 or newer, and Git has to be able to store `refs/remotes/origin/main`.

### What the README says

- The three commands in a line each, with a link to their spec.
- They aren't ready for a real project: an agent that works for over an hour can lose its task, because nothing calls `alive` yet.
- All agents' clones have to fetch from and push to one and the same repo, not to forks of it. Otherwise two agents can get one task.
- They need Git 2.29 or newer. They read the time from github.com, and give up without it.

## Final proof

Three races in a row, as in the plan. The judge also checks that the raced `warpurse/__main__.py` and the one in the pull request are the same file, by Git's own hash. After the merge the same check is made on main.

## Bugs already known

| Bug | What happens to it |
| --- | --- |
| Epic 4's 1, 2, 4 and 5 | Gone. They're in the design that this epic leaves out |
| Epic 4's 3: a damaged note of GitHub's `main` makes every command give up | The commands no longer make a note of their own. If Git's own is damaged, they still give up, as on main today |
| An unusual fetch setting: a command can move a branch of the clone off unpushed work | Fixed |
| **New:** a clone where Git can't store `refs/remotes/origin/main` ends in `gave up` | Filed. Nothing is claimed |
| A leftover lock, and a mirror clone, end in `gave up` | Still filed. Nothing is claimed |
| Clones that push to different addresses can both get one task | Still filed. Named in the README |
| **New:** an agent whose clone fetches from one repo and pushes to another can claim, but can't use `alive` or `finish` | Filed with the one above. Its task can be taken over after 60 minutes |
| Everything else in the result files of epics 2 to 4 | Still filed, with no change |
