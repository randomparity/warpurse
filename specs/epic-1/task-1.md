# Task 1: try GitHub's rules in the scratch repo

**Delivers:** a setup script the owner runs once, a script that removes what it made, and a probe for each GitHub behaviour the rest of the epic depends on.

## Shared rules for the epic

- **Language:** Python's standard library, plus git, gh and ssh-keygen.
- **Repos:** code and specs here, on one branch. Toy changes in the public repo `warpurse-scratch`. Toy claims, limits and approvals in the private repo `warpurse-scratch-claims`, which builders can't open.
- **Proof runs:** a comment on an issue in the scratch repo starts one: `/prove <commit> <mode>`. It works only for the accounts named at setup, and only for a commit on the epic's branch in this repo. The signature that Claude Code adds to an agent's comment may follow, and nothing else.
- **Scratch keys are throwaway:** the code under test runs with them, so they open nothing but the two scratch repos. They go when the repos are removed.
- **Later fixes to the fixed files:** the batch key can move the scratch repo's main, so a proof run can correct a fixed file, or name another epic branch, without the owner. Every `probes` run starts by putting that version's fixed files on main. It can't change rules, keys or settings, and a new branch has to be named in `allowed.json` before the old one goes. A builder's code runs in proof runs, so in the scratch repo the gate guards against strangers and mistakes, not against a hostile builder.

## The probes

| | Probe | Expected answer | Run from |
| --- | --- | --- | --- |
| 1 | A builder pushes to main | Refused by a rule, and main hasn't moved | proof run |
| 2 | The batch script's key pushes to main | Accepted | proof run |
| 3 | The batch script's key force-pushes to main | Refused by a rule, and main hasn't moved | proof run |
| 4 | A builder tries to edit the rules that protect main | Refused, and the rules are unchanged | proof run and a builder's session |
| 5 | A workflow on another branch asks for the batch script's key | Gets nothing | proof run |
| 6 | An account that isn't on the list comments to start a proof | Nothing starts | proof run, by replaying the gate with another name |
| 7 | A comment names a commit outside the epic's branch | Nothing starts | a builder's session |
| 8 | The batch script's key pushes a batch branch | The tests start | proof run |
| 9 | A pull request's commits reach main by a push | It shows as merged | proof run |

Probe 6 can't be run for real without a second GitHub account. It runs the gate from the scratch repo's main with another account's name, so what it leaves untested is GitHub reporting the right name.

Two more are checked beside the nine: the claims key opens the claims repo, and a builder can't, from a proof run or from a session.

A failure for any other reason, such as a lost connection, is a failed probe and never a refusal.

**If main can't be protected this way:** stop, and ask the owner whether agents should get a GitHub account of their own.

## The setup script

`python3 scratch/setup.py` shows what it will do, waits for the owner to type `yes`, and then:

1. creates both scratch repos, or reuses the ones it made earlier. It stops if a repo with that name exists that it didn't make
2. puts the fixed files on the public repo's main: a test workflow, a proof workflow, the gate and one toy test
3. sets two rules on main. Only deploy keys may update it, and nobody, deploy keys included, may force-push or delete it
4. makes a `proof` environment that only main can use
5. makes one write key for each repo and stores the private halves as secrets of that environment
6. reads everything back and says whether it matches

It can be run again without harm. A second run replaces the keys. While it updates the fixed files the first rule is off, and it's back on even if the update fails. If GitHub can't be reached for a minute, the script says that main isn't protected. Private keys exist only in a temporary folder that is deleted before the script ends. It stops if the public repo has a write key it didn't make, because GitHub's exception covers every such key. It only ever talks to github.com, whatever gh is set to, and leaves a renamed repo alone.

`python3 scratch/remove.py` deletes both repos after the owner types `delete`, and only if the setup script made them.

## Tests written first

1. A first run ends with exactly the state above.
2. A second run ends with the same state, one key for each repo and new secrets.
3. A repo it didn't make stops it before anything changes, in both scripts.
4. A failed file update still leaves both rules on.
5. No private key is left on disk or printed, also when a step fails.
6. A foreign write key stops it.
7. Without `yes`, nothing changes. A login that lacks the needed rights stops with the command that fixes it.
8. The gate accepts only a listed account, a well-formed comment and a commit on the epic's branch. It refuses a commit on another branch, an unknown commit and extra text.
9. The workflows pass actionlint, use no third-party actions and never put a comment's text into a command.
