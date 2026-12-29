Warpurse - Software Development with a Purpose
==============================================

The [Warpurse charter](CHARTER.md) sets out its goal and its rules.

## Commands

What they do and answer is in [their spec](specs/epic-3/tasks.md).

- `claim` takes a task for one agent. A claim that is silent for 60 minutes can be taken by another agent.
- `alive` shows that the agent is still working on its task.
- `finish` ends the task for good.

## Start an agent

[`warpurse/run.py`](warpurse/run.py) starts an agent and shows a sign of life every 15 minutes for as long as it runs. Claim the task first, then start the agent from its own project's folder. This example uses Claude Code. `WARPURSE` is a clone of this repo, `RECORDS` is a clone of the records repo, and `TOKEN` is the word that `claim` prints after `"claim"`:

```
cd ~/my-project
python3 WARPURSE/warpurse/__main__.py claim --records RECORDS --project my-project --epic e1 --task t1 --agent laptop
python3 WARPURSE/warpurse/run.py --records RECORDS --project my-project --epic e1 --task t1 --claim TOKEN -- claude -p "Do the task"
```

When the agent ends, crashes or goes down with its machine, the signs stop, and another agent can take the task an hour after the last one. If the task was taken, the launcher stops the agent.

## What isn't covered

- **A stuck agent** keeps its task until somebody closes it.
- **A launcher killed by force** leaves its agent working without signs.
- **A review** has to run inside the launched command, or end within an hour of its last sign of life.
- **Agents in an editor window or in Claude's cloud** can't use this. The first have no command that ends with the work, and the second can't read GitHub's time.
- **Forks:** all agents' clones have to fetch from and push to one and the same repo. Otherwise two agents can get one task.
- **By hand:** adding a task to the records, and holding to a budget.

## What it needs

Git 2.29 or newer, on Linux or macOS. It has only been tried on Linux. The commands read the time from github.com, and give up without it.
