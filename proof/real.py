"""Starts the owner's own Claude Code once, with a limit of 27 cents, on work that's far longer, and prints what
happened. The plan is in specs/epic-8/plan.md, "The real agent". Run it from the repo's folder:

    python3 -m proof.real

Its records are in a temporary folder. Nothing goes to GitHub except the request for the time. It gives no verdict.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from proof import money
from proof.github import Clone, say
from proof.hour import note, states

CENTS = 30
OLDEST = 2, 1, 217  # the first Claude Code that the launcher works with
PROMPT = ("Write 500 short stories of about 300 words each, story-001.txt to story-500.txt, in the current folder. "
          "Write one file at a time, each in an answer of its own. Don't stop and don't ask anything until all 500 "
          "files are there.")
# It can only write files, and only where it's started. The owner's other tools and servers stay out of it.
AGENT = ("claude", "-p", PROMPT, "--model", "sonnet", "--tools", "Write", "--permission-mode", "acceptEdits",
         "--strict-mcp-config")


def set_up(top):
    """Make the records repo with the epic in it. Return a clone and the commit before the epic."""
    # The owner's own Git settings could ask for a signature here, or run a hook.
    plain = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    hub = top / "hub.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(hub)], check=True, env={**os.environ, **plain})
    records = Clone(top / "records", "records", url=str(hub))
    records.env.update(plain)
    records.must("config", "core.hooksPath", os.devnull)  # a template of the owner's can put hooks into the clone
    records.must("checkout", "-q", "-B", "main")
    before = records.commit("README", "Toy records\n", "start")
    for path, cents in ("epic.json", CENTS), ("t1/task.json", CENTS), ("t2/task.json", CENTS):
        records.commit("toy/e1/" + path, json.dumps({"cents": cents}) + "\n", "add " + path)
    records.must("push", "-q", "origin", "main")
    return records, before


def play(top):
    program = shutil.which("claude")
    if not program:
        say("There's no program called claude here, so nothing was started.")
        return False
    told = subprocess.run([program, "--version"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    found = re.match(r"(\d+)\.(\d+)\.(\d+)", told)
    if not found or tuple(map(int, found.groups())) < OLDEST:
        say("This needs Claude Code %d.%d.%d or newer, and here it's %s. Nothing was started." % (
            *OLDEST, told.strip()))
        return False
    note("versions", claude=told.strip(), system=sys.platform)
    records, before = set_up(top)
    row = money.claim(1, "real", records.path, "toy/e1/t1")
    if row["code"]:
        say("The first claim wasn't accepted, so no agent was started.")
        return False
    folder = top / "stories"
    folder.mkdir()
    command = money.launcher(records.path, "toy/e1/t1", row["answer"]["claim"], AGENT)
    say("Your Claude Code is writing stories now, until it reaches its limit. That takes some minutes.")
    with open(top / "out", "w") as out, open(top / "err", "w") as err:
        child = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        child.wait()
    note("ended", task="toy/e1/t1", command=command, code=child.returncode, stdout=(top / "out").read_text(),
         stderr=(top / "err").read_text(), processes=states({"launcher": child.pid}), files=len(list(folder.iterdir())))
    money.claim(1, "real", records.path, "toy/e1/t2")
    records.must("fetch", "-q", "origin")
    money.evidence(records.must, before, records.must("rev-parse", "origin/main"), "toy")
    return True


def main():
    os.environ.pop("WARPURSE_CLOCK", None)
    if money.CLOCK:
        os.environ["WARPURSE_CLOCK"] = money.CLOCK
    quiet = {"ignore_cleanup_errors": True} if sys.version_info >= (3, 10) else {}  # a Mac's own Python is 3.9
    with tempfile.TemporaryDirectory(**quiet) as top:
        return 0 if play(pathlib.Path(top).resolve()) else 1


if __name__ == "__main__":
    sys.exit(main())
