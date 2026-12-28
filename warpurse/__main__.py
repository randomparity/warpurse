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

LIMIT, STEP = 90, 20  # seconds for the whole command, and for one git command
# So that no hook adds to a commit, and no colour hides what became of a push.
SETTINGS = ("-c", "core.hooksPath=/dev/null", "-c", "color.push=false", "-c", "color.transport=false")
# Any of these would send git to a folder other than the clone, or to other branches.
STRAY = ("GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE")


class GaveUp(Exception):
    """The time is up, and nobody can say whether the claim stands."""


class WentWrong(Exception):
    """This look told nothing."""


def name(text):
    if not re.fullmatch("[a-z0-9-]+", text):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and hyphens")
    return text


def clone(text):
    if not text or not (pathlib.Path(text) / ".git").exists():  # an empty text would mean the current folder
        raise argparse.ArgumentTypeError("this isn't a git clone")
    return pathlib.Path(text).resolve()


def git(folder, end, *args):
    """Run git, print what it says, and raise unless it succeeded. After too long it's killed with all it started."""
    left = end - time.monotonic()
    if left <= 0:
        raise GaveUp("no clear answer in %d seconds" % LIMIT)
    env = {name: value for name, value in os.environ.items() if name not in STRAY}
    env.update(LC_ALL="C", GIT_DIR=str(folder / ".git"), GIT_WORK_TREE=str(folder))  # or git may pick another folder
    child = subprocess.Popen(["git", *SETTINGS, *args], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             start_new_session=True)
    try:
        said = child.communicate(timeout=min(STEP, left))[0]
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        raise WentWrong("git took too long") from None
    sys.stderr.write(said)
    if child.returncode:
        raise WentWrong("git %s failed" % args[0])


def look_and_push(args, token, end):
    """Return the exit code and answer. A push that didn't end well proves nothing, so it raises WentWrong."""
    task = args.records / args.project / args.epic / args.task
    mine = task / ("claimed-%s.json" % token)
    git(args.records, end, "fetch", "-q", "origin", "refs/heads/main")
    git(args.records, end, "reset", "-q", "--hard", "FETCH_HEAD")
    git(args.records, end, "clean", "-ffdqx")
    if not (task / "task.json").exists():
        return 1, {"error": "no such task"}
    if mine.exists():  # an earlier push did arrive
        return 0, {"claim": token}
    if any(task.glob("claimed-*.json")):
        return 3, {"refused": "taken"}
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    mine.write_text(json.dumps({"at": at, "agent": args.agent}) + "\n")
    git(args.records, end, "add", "-f", "--", str(mine.relative_to(args.records)))
    git(args.records, end, "commit", "-q", "-m", "claim %s/%s/%s" % (args.project, args.epic, args.task))
    git(args.records, end, "push", "origin", "HEAD:refs/heads/main")
    return 0, {"claim": token}


def claim(args, token, end):
    """Whatever goes wrong, a push that's turned away or a lost reply included, look again with the same token."""
    while True:
        try:
            return look_and_push(args, token, end)
        except (WentWrong, OSError) as error:
            print("%s, so it looks again" % error, file=sys.stderr)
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
    except GaveUp as error:
        print(error, file=sys.stderr)
        code, answer = 1, {"error": "gave up", "claim": token}
    print(json.dumps(answer))
    return code


if __name__ == "__main__":
    sys.exit(main())
