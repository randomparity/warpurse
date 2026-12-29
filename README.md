Warpurse - Software Development with a Purpose
==============================================

The [Warpurse charter](CHARTER.md) sets out its goal and its rules.

## Commands

What they do and answer is in [their spec](specs/epic-3/tasks.md).

- `claim` takes a task for one agent. A claim that is silent for 60 minutes can be taken by another agent.
- `alive` shows that the agent is still working on its task.
- `finish` ends the task for good.

They aren't ready for a real project: an agent that works for over an hour can lose its task, because nothing calls `alive` yet.

All agents' clones have to fetch from and push to one and the same repo, not to forks of it. Otherwise two agents can get one task.

The commands need Git 2.29 or newer. They read the time from github.com, and give up without it.
