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


class GaveUp(Exception):
    """Nobody can say whether the claim stands."""


def name(text):
    if not re.fullmatch("[a-z0-9-]+", text):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and hyphens")
    return text


def clone(text):
    if not (pathlib.Path(text) / ".git").exists():  # git would go looking for a clone in the folders above
        raise argparse.ArgumentTypeError("this isn't a git clone")
    return pathlib.Path(text)


def git(folder, end, *args):
    """Return whether git succeeded, and what it said. Past the end it's stopped, with whatever it started."""
    child = subprocess.Popen(["git", *args], cwd=folder, env=dict(os.environ, LC_ALL="C"), stdin=subprocess.DEVNULL,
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
        must(args.records, end, "fetch", "-q", "origin", "main")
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
        must(args.records, end, "add", "-f", str(mine.relative_to(args.records)))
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
