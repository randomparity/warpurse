# Task 2: write the checks

**Delivers:** a proof program that runs checks 1 to 3 from [the plan](plan.md) on GitHub, and the contract that the claim step is built to. Nothing in `warpurse/` is built here.

**Done when:** a proof run in mode `checks` runs all three on GitHub, and each fails because the step it needs is missing.

**Set aside:** checks 4 to 8 were written in the first try and a judge refused them, because wrong versions could pass. They stay in the code for the merge script's epic, which has to repair them first. Their modes `check-4` to `check-8` still run them, and `checks` leaves them out. What's said below about `batch` and checks 4 to 8 is a starting point for that epic, not something this one delivers.

## The contract

The steps are commands of one Python package, `warpurse`, run as `python3 -m warpurse <command>`. The checks use them only from the outside. Every command prints one JSON object as its last line of stdout, sends everything git says to stderr, and ends with 0 for done, 3 for refused, or anything else for an error.

| Command | Refusals |
| --- | --- |
| `claim --records DIR --project P --epic E --task T --agent NAME` prints `{"claim": TOKEN}` | `taken`, `money`, `minutes`, `closed`, `tries`, `clock`, `busy` |
| `beat --records DIR --claim TOKEN` | `ended` |
| `finish --records DIR --claim TOKEN --spent USD --commit SHA --pull N` | `ended` |
| `batch --records DIR --repo DIR --github OWNER/NAME --project P` runs until no approved change is left that can land, and prints `{"landed": [...], "returned": [...], "waiting": [...]}` as lists of tokens | |

A refusal prints `{"refused": WORD}`. `DIR` is a clone whose `origin` already has the right to push. `batch` reads the tests' result with the token in `GITHUB_TOKEN`.

A command that isn't built yet must end with argparse's own `invalid choice: '<command>'`. That, or Python finding no `warpurse` module, is what the checks report as `MISSING`.

**Killing the batch script:** when `WARPURSE_KILL_AT` names a stage, `batch` kills itself with SIGKILL on reaching it. The stages are `before-tests`, `during-tests`, `after-tests`, `between-halves` and `after-main`.

## The records

One branch, `main`, in the private repo. One JSON file for each event, added and never changed or deleted. Times are UTC, as `2026-12-28T17:00:00Z`. Dollars are numbers.

| File | Fields |
| --- | --- |
| `P/limits.json` | `usd`, `minutes`, `silent_seconds` |
| `P/E/epic.json` | `usd`, `minutes`, `review_on` |
| `P/E/minutes-ID.json` | `at`, `minutes`, `kind` |
| `P/E/T/task.json` | `usd`, the amount one try sets aside |
| `P/E/T/claimed-TOKEN.json` | `at`, `agent`, `usd`, `try` (1 or 2) |
| `P/E/T/beat-TOKEN-N.json` | `at` |
| `P/E/T/finished-TOKEN.json` | `at`, `usd` really spent, `commit`, `pull` |
| `P/E/T/ended-TOKEN.json` | `at`, `why` (`silent`), `usd` charged, which is the full amount |
| `P/E/T/approved-COMMIT.json` | `at`, `claim`, `judge` |
| `P/E/T/returned-TOKEN.json` | `at`, `why` (`conflict` or `failed`), `detail` |
| `P/E/T/merged-TOKEN.json` | `at`, `commit` of the change, `main` it landed in, `batch`, `usd` |

- A token is made of lowercase letters and digits only, so it can stand in a file name.
- A claim is open until it has a finished, ended, returned or merged file. An open claim holds its full amount. A finished one holds what was really spent.
- `finished` and `ended` exclude each other. So do `merged` and `returned`.
- A task is free when it has no claim, or when its latest claim is ended or returned. A return for a conflict doesn't use up a try. Two used tries close the task as missed.
- Any `claim` may end silent claims, of its own task or of any other in the project. A third claim is refused with `tries` once the second try is over, and a second try that went silent is ended and charged first.

## The proof program

- **Modes:** `checks` runs checks 1 to 3. `check-1` to `check-8` run one. `checks-60min` is `checks` with the full 60 minutes in check 3. `probes` stays as it is.
- **Fresh ground:** each check uses its own project name, made from the run's number, the attempt and the check.
- **Races (checks 1 and 2):** machine 0 writes the toy limits, epic and tasks, then a start time at least 45 seconds ahead. Machines 1 to 8, or 1 to 12, prepare their clones, wait for that second and run `claim` once. Each prints the command's raw stdout, stderr and exit code, and adds them to the records repo under `proof/RUN/CHECK/MACHINE.json`, at least 45 seconds after the start so that these pushes can't collide with the claims.
- **Check 3** runs on machine 12 while machine 0 does the others, because it waits.
- **Checks 4 to 8** run on machine 0, one after another, because they share main. A stand-in builder makes toy branches and pull requests with the workflow's token, claims and finishes each task, and a stand-in judge writes the approvals.
- **Toy code:** a change adds `toy/numbers/NAME.txt` holding a number. The locked test `toy/test_numbers.py`, a new fixed file, passes when every file there holds a whole number below 100. A bad change holds a word.
- **Machines don't poll GitHub's API** in a race. They poll with git, since the workflow's token gets 1,000 API requests an hour.

**What each run prints,** so that a judge can count without trusting the program's verdict:

1. the version under test
2. every machine's raw output for each command it ran
3. every record of the toy projects, in full, with `git log --reverse --name-status` for them
4. every move of the scratch repo's main during the run, from GitHub's own activity list, and the tests' result for each commit main moved to
5. a last block with one line for each check: `PASS`, `FAIL` with the reasons, or `MISSING` when the command doesn't exist. Only `PASS` for every check that ran ends the run as a success

## What each check decides

Each decision is a function of its own that takes the collected evidence and returns a list of problems, so that it can be tested with made-up evidence.

| Check | It fails unless |
| --- | --- |
| every check | no record was changed, renamed or deleted after it was added, going by the records' git history |
| 1 | eight machines answered, one with a claim that matches the only claimed file, seven with `taken`, and at least one machine's git output shows a push GitHub turned away as out of date |
| 2 | four races of twelve. Each dollar race starts with one ended claim that was charged its full 10 and one finished claim that really spent 4, and a limit of 64. In the project's race those two and the twelve tasks are spread over two epics. With the epic's dollars, and again with the project's: exactly five claims of 10, seven `money`, and at least one push turned away in each. With the epic's minutes used up, and again with the project's: twelve `minutes` and no claim |
| 3 | a run that sent one sign of life and then went silent has its claim ended with the full amount charged, no earlier than the limit after that sign, one of two waiting builders gets the task as try 2, the dead run's late `beat` and `finish` are refused with `ended` and add nothing, a run that keeps beating until the last claim keeps its own, and after a second silent failure, which is ended and charged too, a third claim is refused with `tries` |
| 4 | five changes land with one tests run, main is exactly the tested commit, five merged records, and five pull requests that GitHub shows as merged |
| 5 | main is moved by another tested commit while the batch's tests run. That commit is still in main, the batch was tested again on top of it, all changes land, and no new approval was written |
| 6 | the four good changes land, the bad one has one `returned` record with `failed` and a detail that names the test, and its task can be claimed as try 2 |
| 7 | none of these is in main or has a merged record: no approval, edited after approval, an ended claim, a change carrying an unapproved change, an altered locked test, and a conflict with a change that landed. Only the conflict has a `returned` record, with `conflict`. One good change in the same batch does land. A builder's own push to main is refused by the rule |
| 8 | for each of the five stages: the first `batch` died by SIGKILL, the second one finishes the job, every good change has exactly one merged record, and the bad one in the split batch has exactly one returned record. Every commit main moved to during the check has a tests run that succeeded before the move |

## Repairs that come first

From the judging of task 1. Each needs a test that fails first:

1. `install` tries three times, a few seconds apart, before it gives up.
2. `install` runs the new `gate.py` on a signed `/prove <this version> probes` before it pushes, and refuses to push a gate that doesn't answer go. A bad gate would lock agents out.
3. One failing or crashing probe is recorded as a fail, and the rest still run. `steps` can be null in GitHub's answer.
4. `install` never forces a push, and uses the batch key.
5. The tests compare the `env`, `outputs` and `run` lines of both workflows exactly.

## Tests written first

1. For every decision function: good evidence gives no problems, and each single thing in the table above, spoiled by itself, gives one.
2. The evidence that a push was turned away: git's "fetch first", "non-fast-forward" and "cannot lock ref" count. A lost connection or a rule refusal doesn't.
3. A missing command gives `MISSING`, never `PASS` and never a crash. A command that dies, hangs or prints something else gives `FAIL`.
4. The run ends as a failure when any check failed, was missing or never reported.
5. The start time is far enough ahead, and a machine that comes late says so and fails the race.
6. No key, token or address with a token appears in anything printed.
7. The whole program runs locally, with bare repos in place of GitHub and a stand-in for the API, and shows three times `MISSING`.
8. A small stand-in for the claim step, kept with the tests, passes checks 1 to 3. Each of these wrong versions of it fails at least one: it doesn't look again after a refused push, it counts only open claims as money used, it charges finished claims in full, it ignores the project's limit or counts one epic only, one sign of life keeps a claim forever, it ignores signs of life, a late finish is accepted, a third try is allowed, it rewrites a record, it claims for nothing (0 dollars). A version that ends every silent claim in the project passes.

## Added after the first try

- Each check prints its evidence as JSON, so that a reader can count.
- `install` also replays an unlisted account against a new gate, and refuses to push unless the answer is no.
