# Warpurse epic 5: three takeover races

Approved by the owner on December 29, 2026. Limits are kept out of this repo.

Three races on GitHub show whether a silent agent's task goes to exactly one other agent. The commands and the race program are already built and approved, so nothing new gets written.

**Replaces:** [epic 4, takeover](https://github.com/randomparity/warpurse/blob/main/specs/epic-4/report.md), which closed as missed before its first race.

**Outcome:** when an agent has been silent for 60 minutes, exactly one other agent gets its task.

**Review date:** January 8, 2027.

## Finish line

On GitHub, one unchanged version of the commands passes this race three times in a row, with nobody stepping in. That version is [631e8c4](https://github.com/randomparity/warpurse/tree/631e8c4), or e87b693 if the first row of the failure table applies. Points 1 to 6 are epic 4's, word for word:

1. Eight machines claim one task in the same second. Another agent claimed it 2 hours earlier, and its last sign of life is at least 61 minutes old.
2. Exactly one machine is told that it has the task.
3. Every other machine that ran the command is told `taken`.
4. One commit adds the old claim's end and the new claim, and nothing else. The new claim holds the winner's name and the token it was told. The end names the new claim and the old agent's last sign of life.
5. Both new records are dated at least 60 minutes after that sign of life. Their time is no more than 5 seconds before the shared start or after the last machine's answer.
6. Nothing else in the toy project was added, changed or removed.

**A race that fails:** any of points 2 to 6 isn't true, or the log can't show it. This is decided first, and the row starts again at zero.

**A race that doesn't count:** nothing above went wrong, but GitHub turned away no push as out of date, so the machines never collided, or fewer than eight started within one second after the shared start. It neither adds to the row nor breaks it.

## Steps

1. **Publish.** One commit to main adds this plan and its list of leftovers, so the finish line is public before the first race.
2. **Race.** A comment on the scratch repo starts each race, one at a time. The version is already on the branch that the scratch repo accepts, so nothing has to be pushed to it.
3. **Count.** After the third pass, a judge who built nothing counts all three from the machines' own logs, not from the program's verdict. The judge also checks what the program can't:
    - the 5 seconds in point 5
    - a loser whose answer never arrived, which the program doesn't count as the failure it is
    - a stray record in the neighbouring toy project
    - both new records in full, and each machine's own log
4. **Record.** A second commit to main adds a result file with links to the races, what's proven and what isn't.

### When something goes wrong

The judge decides which row applies.

| What happens | What follows |
| --- | --- |
| A race fails because of how epic 4's tasks 1 and 3 reach GitHub | Both changes are undone, as the charter says. One new row starts on [e87b693](https://github.com/randomparity/warpurse/tree/e87b693), which has the commands from before them and the same race program. Judges approved both, so there's still nothing to build |
| A race fails because of anything else in the commands or the race program, or nobody can tell why | The work stops. The owner gets the one question: change the epic to add a fix, or close it as missed |
| A race fails though both followed their spec, for example because GitHub couldn't be reached | One new row on the same version. The second time, the same question |
| Three races in total don't count, or one can't start | The same question |
| The limits run out, or the review date passes | The epic closes as missed |

A bug that turns up without failing a race is filed, and the races go on.

## Which code races, and what reaches main

No code reaches main in this epic. The commands stay on the branch. Moving them to main is a separate decision for the owner, once the result is in.

Main has moved on since 631e8c4: pull request 3 gave `claim`'s push two options. The branch's version has the same two. Git still reports a conflict in that one file, and taking the branch's version settles it. Main would then hold exactly the commands that raced, byte for byte. Tried on one machine: with that version on today's main, all ten test files of the commands pass, pull request 3's included.

One thing speaks against doing that unchanged. In a very rare setup, bug 1 in the leftovers, the raced version lets two agents get the same task where main's `claim` doesn't.

If the row passes on e87b693 instead, that no longer holds, because those commands lack the two options.

## What the races prove

| | Proven on GitHub afterwards? |
| --- | --- |
| One of eight agents takes over a silent task | Yes |
| `claim` reaches GitHub the way epic 4 built it, in an ordinary clone | Yes |
| `claim` goes by GitHub's clock and not the machine's own | No. It runs with it, but the log can't show which one it read |
| A claim that isn't silent yet is left alone | No, one machine only |
| `alive`, `finish`, and the refusal of a finished task | No, one machine only |
| The old agent acts in the same second as a takeover | No, one machine only |
| Unusual Git settings, unpushed work and lost replies | No, one machine only |
| Clones that push to different addresses | No. Two of them can both be told that they have the task |
| Main's own `claim`, since pull requests 2 and 3 | No, it hasn't raced since |
| A real hour of silence | No, nowhere. The race plants records with old dates, and the command applies its real limit to them |

Nothing calls `alive` every 15 minutes yet. Until something does, an agent that works for over an hour can lose its task to this very command. So the commands aren't ready for a real project, whatever the races show.

## Where this epic can't follow the charter yet

The owner approved these with the plan, for this epic only:

- **Epic 1's branch:** the races use `claude/project-thread-lvg07t`, because the scratch repo starts races only for it.
- **A bug on main that can lose work stays there:** with one unusual fetch setting, `claim` moves local `main` off an unpushed commit. Git's own history of the branch still has it. The branch fixes it. The charter sends such a fix to an upkeep epic, and there isn't one yet.
- **More than 20 bugs may be waiting:** the charter then holds new epics. About 25 are open, not counting gaps in tests, and few have a failing test. The owner let this epic start anyway.
- **A bug that breaks the finish line isn't fixed right away:** the owner is asked first, because nothing is set aside for building.
- **Done by hand:** assigning the work, adding up the budget, and checking the cost after each stretch instead of during it.
- **Limits kept in a private document, and no constitution yet:** as in the epics before.
