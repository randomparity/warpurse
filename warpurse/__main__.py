"""Claims a task so that only one run gets it. The spec is in specs/epic-2/tasks.md."""

import argparse
import json
import os
import pathlib
import random
import re
import secrets
import signal
import subprocess
import sys
import time

LIMIT = 90  # seconds
# So that no hook adds to a commit, and no colour hides what became of a push.
SETTINGS = ("-c", "core.hooksPath=/dev/null", "-c", "color.push=false", "-c", "color.transport=false")
# Any of these would send git to a folder other than the clone, or to other branches.
STRAY = ("GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE")


class GaveUp(Exception):
    """Nobody can say whether the claim stands."""


def name(text):
    if not re.fullmatch("[a-z0-9-]+", text):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and hyphens")
    return text


def clone(text):
    if not text or not (pathlib.Path(text) / ".git").exists():  # an empty text would mean the current folder
        raise argparse.ArgumentTypeError("this isn't a git clone")
    return pathlib.Path(text).resolve()


def git(folder, end, *args):
    """Return whether git succeeded, and what it said. Past the end it's stopped, with whatever it started."""
    env = {name: value for name, value in os.environ.items() if name not in STRAY}
    env.update(LC_ALL="C", GIT_DIR=str(folder / ".git"), GIT_WORK_TREE=str(folder))  # or git may pick another folder
    child = subprocess.Popen(["git", *SETTINGS, *args], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             start_new_session=True)
    try:
        said = child.communicate(timeout=max(0, end - time.monotonic()))[0]
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        raise GaveUp("git took too long") from None
    sys.stderr.write(said)
    return child.returncode == 0, said


def must(*args):
    if not git(*args)[0]:
        raise GaveUp("git failed")


def claim(args, token, end):
    """Look, and push a claim if the task is free. A push that's turned away proves nothing, so look again."""
    task = args.records / args.project / args.epic / args.task
    mine = task / ("claimed-%s.json" % token)
    while True:
        must(args.records, end, "fetch", "-q", "origin", "refs/heads/main")
        must(args.records, end, "reset", "-q", "--hard", "FETCH_HEAD")
        must(args.records, end, "clean", "-ffdqx")
        if not (task / "task.json").exists():
            return 1, {"error": "no such task"}
        if mine.exists():
            return 0, {"claim": token}
        if any(task.glob("claimed-*.json")):
            return 3, {"refused": "taken"}
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        mine.write_text(json.dumps({"at": at, "agent": args.agent}) + "\n")
        must(args.records, end, "add", "-f", "--", str(mine.relative_to(args.records)))
        must(args.records, end, "commit", "-q", "-m", "claim %s/%s/%s" % (args.project, args.epic, args.task))
        pushed, said = git(args.records, end, "push", "origin", "HEAD:refs/heads/main")
        if pushed:
            return 0, {"claim": token}
        if not re.search(r"^ ! \[(remote )?rejected\]", said, re.M):
            raise GaveUp("the push got no clear answer")
        time.sleep(random.random())


def main():
    parser = argparse.ArgumentParser(prog="warpurse")
    command = parser.add_subparsers(dest="command", required=True).add_parser("claim")
    command.add_argument("--records", type=clone, required=True)
    for option in ("project", "epic", "task", "agent"):
        command.add_argument("--" + option, type=name, required=True)
    args, token = parser.parse_args(), secrets.token_hex(8)
    try:
        code, answer = claim(args, token, time.monotonic() + LIMIT)
    except (GaveUp, OSError) as error:
        print(error, file=sys.stderr)
        code, answer = 1, {"error": "gave up", "claim": token}
    print(json.dumps(answer))
    return code


if __name__ == "__main__":
    sys.exit(main())
