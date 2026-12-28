# Task specs

All tasks build on the merged `claim` command. The finish line is in [plan.md](plan.md).

## The commands

```
python3 -m warpurse claim  --records DIR --project P --epic E --task T --agent NAME
python3 -m warpurse alive  --records DIR --project P --epic E --task T --claim TOKEN
python3 -m warpurse finish --records DIR --project P --epic E --task T --claim TOKEN --commit SHA
```

- **DIR** is a clone of the records repo. A command never changes its branches, its staged changes or its files. It only fetches, adds Git objects and pushes, and Git may update its own note of where GitHub’s `main` is.
- **TOKEN** is what `claim` printed, in lowercase letters and digits. **SHA** is the full 40-character commit that holds the finished work.
- **Everything else** about options, output, the 90-second limit, tries and lost replies is as in [epic 2’s spec](../epic-2/tasks.md). Each try starts with a new look at GitHub’s `main`. A command never forces a push.

### Records

All on the records repo’s `main`. A record is added once and never changed or removed.

| File in `P/E/T/` | Holds |
| --- | --- |
| `task.json` | Its presence means the task exists |
| `claimed-TOKEN.json` | `at` and `agent`, as today |
| `alive-TOKEN-SIGN.json` | `at`. SIGN is random, and made once by each `alive` command |
| `finished-TOKEN.json` | `at` and `commit` |
| `ended-TOKEN.json` | `at`, `silent_since`, which is the time of its last sign of life, and `by`, the token of the claim that replaced it |

- **A claim is open** until it has a finished or an ended record. It never has both.
- **A claim’s last sign of life** is the latest `at` among its own claimed and alive records.
- **A claim is silent** when its last sign of life is 60 minutes old or more. A claim is never silent while any of its times can’t be read.
- **Being silent changes nothing by itself.** The claim ends only when another agent takes the task.

### Which clock

Every `at`, and every decision about silence, uses GitHub’s clock: the `Date` header of its answer to a small web request, whatever the answer’s status. The request goes to `https://github.com/robots.txt?WORD`, with a new random WORD each time. Without it, GitHub’s answer comes from a cache and holds an old time: 3 to 13 seconds old in seven tries on GitHub’s own machines, against less than a second with it. So no machine’s own clock matters. A command reads it again at each try that needs it. An answer that rests on the records alone, like `no such task`, `finished` or `ended`, needs no time. If it can’t get a time, that try has gone wrong, and the command looks again until its 90 seconds are over.

`WARPURSE_CLOCK` can name another address for the time, for tests without internet. It changes where the time comes from, not the 60 minutes. On GitHub, the race program takes it out of the environment before it runs a command, and prints that it did. Task 5’s test on one machine sets it to a local clock.

A wrong time can end a claim too early or too late. It can’t let two agents finish one task, because that rests on the order of pushes and not on any clock.

### Every answer

“A look” means fetching GitHub’s `main` after the command started. The first row that fits decides.

| `claim` | Answer | Exit code |
| --- | --- | --- |
| A look finds no `task.json` | `{"error": "no such task"}` | 1 |
| This run’s own claim is there and open | `{"claim": TOKEN}` | 0 |
| Any claim of the task is finished | `{"refused": "finished"}` | 3 |
| Any claim of the task is open and not silent | `{"refused": "taken"}` | 3 |
| None of these | It pushes one commit: its claimed record, and an ended record for each silent claim. If GitHub accepts it: `{"claim": TOKEN}` | 0 |

| `alive` | Answer | Exit code |
| --- | --- | --- |
| A look finds no claimed record for TOKEN in this task | `{"error": "no such claim"}` | 1 |
| The claim has ended | `{"refused": "ended"}` | 3 |
| This command’s own sign is there | `{"alive": TOKEN}` | 0 |
| The claim is finished | `{"refused": "finished"}` | 3 |
| None of these | It pushes one alive record. If GitHub accepts it: `{"alive": TOKEN}` | 0 |

| `finish` | Answer | Exit code |
| --- | --- | --- |
| A look finds no claimed record for TOKEN in this task | `{"error": "no such claim"}` | 1 |
| The claim has ended | `{"refused": "ended"}` | 3 |
| It’s finished with the same SHA | `{"finished": TOKEN}` | 0 |
| It’s finished with another SHA | `{"refused": "finished"}` | 3 |
| None of these | It pushes one finished record. If GitHub accepts it: `{"finished": TOKEN}` | 0 |

Any of them can also end with `{"error": "gave up", "claim": TOKEN}` and exit code 1. Its record may or may not stand. Running `alive` or `finish` again with the same options is always safe.

### What that settles

- **Same moment:** GitHub accepts one push at a time. Whoever’s push lands first wins, and everyone else is turned away, looks again and gets the answer that’s true by then.
- **An agent that comes back late:** if its task was taken, `alive` and `finish` say `ended`, and it has to stop. If nobody took it, it carries on.
- **A late push of code:** a lost agent can still push its own branch, and nothing here stops that. But only the commit in the finished record counts, and it can’t add one. The merging epic has to take that commit and no other.
- **A finished task** can never be claimed again. So `finish` is called only once the work is approved. A change that turns out bad needs a new task, or a record that the merging epic defines.
- **A claim whose command died after the push arrived** has no sign of life after its own time, so it can be taken over 60 minutes after it was made.
- **Signs of life** come every 15 minutes, so a live agent can miss three in a row and keep its task. After `gave up`, it tries again at the next one.

## Task 1: leave the clone’s own work alone

**Delivers:** `claim` as it works today, but without `reset`, `clean` or the clone’s own index. It builds its commit from GitHub’s `main` alone. It fixes epic 2’s known bugs 1, 3 and 5.

**The test** runs one claim in each of four folders:

| | The folder | Right answer |
| --- | --- | --- |
| A | Its `.git` points at another project, whose origin has no such task | `no such task` |
| B | Its `.git` points at a clone of the records with work in progress | The claim, and the pushed commit adds only its record |
| C | The same as B, with an `index.lock` left behind | The same as B |
| D | A sparse clone that hides the task’s folder | The same as B |

Work in progress means an unpushed commit, a staged change, a different unstaged change to the same file, a new file and a stash. All of it is the same after each claim, and so are the current branch and every local branch.

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It moves the current branch, or switches to another one or to none | A and B |
| 2 | It clears or replaces the staged changes | A and B |
| 3 | It changes, removes or stashes a file | A and B |
| 4 | It builds on the clone’s own commits, so unpushed work lands in the records | B |
| 5 | It uses the clone’s own index, so a leftover lock stops it | C |
| 6 | It looks for the task among the clone’s files | D |

Epic 2’s three tests still pass, unchanged.

## Task 2: show a sign of life, on GitHub’s clock

**Delivers:** `alive`, and GitHub’s time in every record that `claim` and `alive` write. It starts with a small mode, `clock`, in the race program, which prints GitHub’s time as GitHub’s own machines see it. If there’s none, the work stops before any of this task is built.

**The test** plants the records it needs. Its clock is a small local web server that is 3 hours ahead of the machine. Like GitHub, it repeats its old time when the same address is asked again.

| | What happens | Right answer |
| --- | --- | --- |
| A | A claim, then two signs of life | Each succeeds and adds one record, dated by the server’s clock |
| B | The claim has ended | `ended`, and nothing added |
| C | The claim is finished | `finished`, and nothing added |
| D | Another agent’s takeover lands after the command’s look and just before its push connects | `ended`, and nothing added |
| E | The connection drops after the sign arrived, or before | `alive`, with one new record |
| F | The claim has been silent for 2 hours and nobody took it | `alive`, with one new record |
| G | TOKEN belongs to a claim of another task | `no such claim` |
| H | The clock accepts the connection and never answers, once for a claim and once for a sign | `gave up` within 100 seconds, and nothing added |

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It writes the machine’s own time, in a claim or in a sign | A |
| 2 | It rewrites an earlier record instead of adding one | A |
| 3 | It accepts a sign for a claim that has ended or finished | B and C |
| 4 | After a push is turned away, it pushes again without looking, or it forces its push | D |
| 5 | It says `alive` without its sign on GitHub | D, E and H |
| 6 | After a lost reply it adds a second sign or refuses | E |
| 7 | It refuses a late sign though nobody took the task | F |
| 8 | It accepts a token that has no claim in this task | G |
| 9 | Without an answer from the clock, it uses the machine’s time or runs on | H |
| 10 | It changes or removes a record, adds any other file, or files its record under another claim or task | Every case |
| 11 | It asks the same address for the time twice, so it can get an old one from a cache | A |

Every earlier test still passes, with `WARPURSE_CLOCK` set from outside to a local clock where there’s no internet.

## Task 3: finish a task

**Delivers:** `finish`, and the refusal `finished` in `claim`.

**The test:**

| | What happens | Right answer |
| --- | --- | --- |
| A | An unrelated record lands after the command’s look and just before its push connects | `finished`, with one record that holds the commit |
| B | The same finish again | `finished`, and nothing added |
| C | A finish with another commit | Refused with `finished`, and nothing added |
| D | The connection drops after the finish arrived, or before | `finished`, with one record |
| E | The claim has ended | `ended`, and nothing added |
| F | Another agent’s takeover lands after the command’s look and just before its push connects | `ended`, and nothing added |
| G | The claim has been silent for 2 hours and nobody took it | `finished`, with one record |
| H | TOKEN belongs to a claim of another task | `no such claim` |
| I | A new claim on a task that was finished just now, and on one whose finished claim is 2 days old | Refused with `finished`, and nothing added |

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It always refuses | A |
| 2 | It says `finished` without its record on GitHub | A, D and F |
| 3 | It pushes again without looking after a push is turned away, or forces it | A and F |
| 4 | The record is missing the commit, or holds another one | A |
| 5 | The same finish again is refused, or adds a second record | B and D |
| 6 | It accepts another commit after the first | C |
| 7 | It accepts a finish for a claim that has ended | E and F |
| 8 | It refuses a late finish though nobody took the task | G |
| 9 | It accepts a token that has no claim in this task | H |
| 10 | A finished task can be claimed again, at once or later | I |
| 11 | It changes or removes a record, adds any other file, or files its record under another claim or task | Every case |

Every earlier test still passes, with `WARPURSE_CLOCK` set from outside to a local clock where there’s no internet.

## Task 4: take over a silent claim

**Delivers:** the rest of `claim`: it ends silent claims and takes their task in one commit. It also changes the planted time in epic 2’s lost-reply test to the current time.

**The test** has one race and nine single cases. In each, the old claim was made 2 hours ago unless it says otherwise.

| | What happens | Right answer |
| --- | --- | --- |
| A | Eight copies go for one silent claim. Every copy’s first push loses to an unrelated record | One claim, seven `taken`. One commit holds both the ended and the new claimed record |
| B | It has three signs. The latest is 59 minutes and 50 seconds old, and its file name sorts between the other two | `taken` |
| C | The last sign of life is 60 minutes and 1 second old | The claim |
| D | The claim is 61 minutes old and has no sign of life at all | The claim |
| E | A sign of life lands after the command’s look and just before its push connects | `taken`, and nothing else added |
| F | A finish lands after the command’s look and just before its push connects | `finished`, and nothing else added |
| G | The connection drops after the takeover arrived | The claim, with one ended and one new claimed record |
| H | The task was taken over before, the old claim has a fresh sign from before it ended, and the present claim is silent | The claim. Only the present claim gets an ended record |
| I | A task whose name starts the same, and the same task in another epic, have fresh signs, and a third task in the epic is finished | The claim |
| J | A claim and a sign made by the commands themselves, then the test’s clock moves on by 61 minutes | The claim, and the old agent’s `alive` and `finish` are told `ended` |

The test’s clock is again 3 hours off the machine’s. It stands still in B and C, so a slow machine can’t push them over the limit.

**Wrong versions it must catch, settled by the judge:**

| | Wrong version | Case |
| --- | --- | --- |
| 1 | It ignores signs of life, goes by one other than the latest, or its limit is under 60 minutes | B |
| 2 | It never ends a claim, its limit is over 60 minutes, or one sign keeps a claim forever | C and D |
| 3 | It goes by the machine’s own clock | B and C, and task 2’s H when GitHub’s time is missing |
| 4 | It pushes the takeover again without looking after a push is turned away, or forces it | A, E and F |
| 5 | It ends the old claim and makes the new one in two commits | A |
| 6 | It takes the task without an ended record, or with one for the wrong claim | A and H |
| 7 | It takes over a claim that’s finished | F |
| 8 | After a lost reply it says `taken`, or claims again | G |
| 9 | It counts another claim’s signs, or another task’s signs or finish | H and I |
| 10 | A loser ends with anything but `taken` and exit code 3 | A |
| 11 | It changes or removes a record, or adds any other file | Every case |

Every earlier test still passes, with `WARPURSE_CLOCK` set from outside to a local clock where there’s no internet. Only the one planted time in epic 2’s lost-reply test changes.

## Task 5: put the race on GitHub

**Delivers:** a new mode, `ending`, in the race program on the epic’s branch, with its own counting. It writes the backdated records, with times counted back from the shared start by GitHub’s clock. It starts the twelve commands, runs the four that follow, and prints the evidence. Before the race it prints GitHub’s time beside its own clock. Nothing in `warpurse/` changes, and the fixed files of the scratch repo stay as they are.

**The test** runs the whole race on one machine against a local Git repo, where the right commands have to pass. Then it spoils that evidence in one way at a time.

**Wrong evidence it must catch, settled by the judge:**

| | Wrong evidence | Verdict |
| --- | --- | --- |
| 1 | A task has two open claims after some commit | Fails |
| 2 | A record was added for a claim after it ended or finished | Fails |
| 3 | A claim ended less than 60 minutes after its last sign of life | Fails |
| 4 | A success without its record, or a refusal that added one | Fails |
| 5 | The old claim’s end and the new claim are in different commits | Fails |
| 6 | A record was changed or removed, or another file was added in the toy project | Fails |
| 7 | A machine, or one of the four commands that follow, gave an answer the finish line doesn’t allow, or none | Fails |
| 8 | A record has no time that can be read | Fails |
| 9 | No push was turned away as out of date | Doesn’t count |
| 10 | A machine started more than a second late | Doesn’t count |

## Final proof

No code changes. A race on GitHub is started, and again after each one ends, until three in a row pass on the version the judge approved. A judge counts from the public logs.

**If a race fails because a command broke its spec,** that version is out. The fix is the second try at the task it belongs to, and the row starts at zero.

**If a race fails though the commands followed their spec,** for example because GitHub couldn’t be reached, the same version may start one new row. If that happens again, the work stops and the owner gets one question.

## Defined, but left off the lists

A judge can file these as bugs, but they don’t hold a task:

- **A claim whose times can’t be read** stays open for good, and only a person can clear it.
- **A hostile agent:** anyone with the records key can write what they like.
- **Malformed options:** a usage message and exit code 2, as today.
- **Claude’s cloud sessions** can’t see GitHub’s time, because their network removes that header. Commands there would give up. They can’t reach the claims either, so nothing is lost today.
