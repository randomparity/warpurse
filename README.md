Warpurse - Software Development with a Purpose
==============================================

The [Warpurse charter](CHARTER.md) sets out its goal and its rules.

## Commands

What they do and answer is in [their spec](specs/epic-3/tasks.md), and what a budget adds is in [another one](specs/epic-8/tasks.md).

- `claim` takes a task for one agent. A claim that is silent for 60 minutes can be taken by another agent.
- `alive` shows that the agent is still working on its task.
- `finish` ends the task for good.
- `start` and `spent` are for an epic with a budget. The launcher below calls them, so that a claim starts one agent only and its cost is written down.

## Start an agent

[`warpurse/run.py`](warpurse/run.py) starts an agent and shows a sign of life every 15 minutes for as long as it runs. Claim the task first, then start the agent from its own project's folder. This example uses Claude Code. `WARPURSE` is a clone of this repo, `RECORDS` is a clone of the records repo, and `TOKEN` is the word that `claim` prints after `"claim"`. With `-I`, no file in your project can take the place of a Python module:

```
cd ~/my-project
python3 -I WARPURSE/warpurse/__main__.py claim --records RECORDS --project my-project --epic e1 --task t1 --agent laptop
python3 -I WARPURSE/warpurse/run.py --records RECORDS --project my-project --epic e1 --task t1 --claim TOKEN -- claude -p "Do the task"
```

When the agent ends, crashes or goes down with its machine, the signs stop, and another agent can take the task an hour after the last one. If the task was taken, the launcher stops the agent.

Keep the records clone for Warpurse alone: a fresh `git clone` with Git's usual settings. Apart from adding tasks and budgets, don't work, fetch or commit in it while agents run. Git needs a name, an email and a way to push without asking.

## Give an epic a budget

An epic's budget and the amount for one claim of a task are files in the records repo, in whole cents. Add them before the epic's first claim. In this example the epic gets 20 dollars, and each claim of its task sets 5 aside:

```
cd RECORDS
git pull origin main
mkdir -p my-project/e1/t1
echo '{"cents": 2000}' > my-project/e1/epic.json
echo '{"cents": 500}' > my-project/e1/t1/task.json
git add my-project
git commit -m "Give e1 a budget"
git push origin HEAD:main

cd ~/my-project
python3 -I WARPURSE/warpurse/__main__.py claim --records RECORDS --project my-project --epic e1 --task t1 --agent laptop
python3 -I WARPURSE/warpurse/run.py --records RECORDS --project my-project --epic e1 --task t1 --claim TOKEN -- claude -p "Do the task, and commit often"
```

- **The claim** is refused with `budget` if its amount no longer fits.
- **The launcher** gives the agent nine tenths of the amount as its limit, and writes down the cost that the agent reports. The rest is free for the next claim. Without a cost, for example after a crash, the whole amount stays charged. If you know the cost, you can write it down with `spent`.
- **The agent** has to be Claude Code 2.1.217 or newer, started as `claude` with `-p`. [Some of its options are barred](specs/epic-8/tasks.md#task-2-the-launcher), such as `--resume` and `--output-format`.
- **Its output** becomes JSON, and appears only when it ends.
- **At its limit** it stops where it is, and can leave work uncommitted. So agents should commit often.

## When a run goes wrong

- **The model refused before its first answer,** for example without a sign-in: nothing is charged. The task can be claimed again an hour after its last sign of life.
- **The command had a mistyped option, or its prompt starts with a hyphen:** the whole amount can stay charged. If nothing was spent, write that down:

  ```
  python3 -I WARPURSE/warpurse/__main__.py spent --records RECORDS --project my-project --epic e1 --task t1 --claim TOKEN --cents 0
  ```

- **In an epic with a budget, don't start the launcher again for the same claim.** It's refused, and holds the task for longer. Claim the task again after the hour.

Known bugs are [the open issues with the label `bug`](https://github.com/randomparity/warpurse/issues?q=is%3Aissue+is%3Aopen+label%3Abug).

## What isn't covered

- **A stuck agent** keeps its task, and its amount, until somebody closes it.
- **A launcher killed by force** leaves its agent working without signs.
- **A review** has to run inside the launched command, or end within an hour of its last sign of life.
- **Agents in an editor window or in Claude's cloud** can't use this. The first have no command that ends with the work, and the second can't read GitHub's time.
- **Forks:** all agents' clones have to fetch from and push to one and the same repo. Otherwise two agents can get one task.
- **By hand:** adding a task to the records.
- **A claim made before its epic had a budget,** or with an older version of Warpurse, isn't limited. After it, every claim in that epic answers `unreadable budget` until you add the amount to that claim's record.
- **An agent started without the launcher** isn't limited, and its cost isn't written down.
- **Codex, Bob and other agents** can't be started in an epic with a budget yet.
- **A little too much:** an agent's last answer, or its subagents, can still take it past its amount.
- **An agent that cheats:** the limit is for agents that go too far, not for ones that work against it.
- **Your own time,** monthly limits for a project, estimates from recent work, a new plan when a task costs double, and a limit on tries. Every new try sets the amount aside again.

## What it needs

Git 2.29 or newer, on Linux or macOS. It has been tried on Linux, and once on a Mac with one agent. The commands read the time from github.com, and give up without it.
