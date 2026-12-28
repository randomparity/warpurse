"""Claims a task so that only one run gets it, shows that the run is alive, and finishes the task for good.
The spec is in specs/epic-3/tasks.md."""

import argparse
import http.client
import json
import os
import pathlib
import random
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

LIMIT, STEP = 90, 20  # seconds for the whole command, and for one git command or web request
# So that no hook adds to a commit, and no colour hides what became of a push.
SETTINGS = ("-c", "core.hooksPath=/dev/null", "-c", "color.push=false", "-c", "color.transport=false")
# Any of these would send git to a folder other than the clone, or to other branches.
STRAY = ("GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE")


class GaveUp(Exception):
    """The time is up, and nobody can say whether the record stands."""


class WentWrong(Exception):
    """This look told nothing."""


def name(text):
    if not re.fullmatch("[a-z0-9-]+", text):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and hyphens")
    return text


def token(text):
    if not re.fullmatch("[a-z0-9]+", text):
        raise argparse.ArgumentTypeError("use the token that claim printed")
    return text


def sha(text):
    if not re.fullmatch("[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError("use the full commit, 40 lowercase hex characters")
    return text


def clone(text):
    if not text or not (pathlib.Path(text) / ".git").exists():  # an empty text would mean the current folder
        raise argparse.ArgumentTypeError("this isn't a git clone")
    return pathlib.Path(text).resolve()


def left(end):
    """Return how many seconds the next step may take."""
    seconds = end - time.monotonic()
    if seconds <= 0:
        raise GaveUp("no clear answer in %d seconds" % LIMIT)
    return min(STEP, seconds)


def git(folder, end, *args, put=None, **more):
    """Run git and return its output, or raise if it failed. After too long it's killed with all it started."""
    timeout = left(end)
    env = {name: value for name, value in os.environ.items() if name not in STRAY}
    env.update(more, LC_ALL="C", GIT_DIR=str(folder / ".git"), GIT_WORK_TREE=str(folder))  # or git may pick another
    child = subprocess.Popen(["git", *SETTINGS, *args], cwd=folder, env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
                             start_new_session=True)
    try:
        said, warned = child.communicate(put, timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        raise WentWrong("git took too long") from None
    sys.stderr.write(warned)
    if child.returncode:
        raise WentWrong("git %s failed" % args[0])
    return said.strip()


def look(args, end):
    """Fetch GitHub's main, and return its commit and the names of the task's files there."""
    git(args.records, end, "fetch", "-q", "origin", "refs/heads/main")
    main = git(args.records, end, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
    task = "%s/%s/%s/" % (args.project, args.epic, args.task)
    paths = git(args.records, end, "ls-tree", "--name-only", main, "--", task).splitlines()
    return main, [path.removeprefix(task) for path in paths]


def push(args, end, main, file, record):
    """Add one record to the task, right on top of main. The clone's own index may hold work, so this uses another."""
    task = "%s/%s/%s" % (args.project, args.epic, args.task)
    blob = git(args.records, end, "hash-object", "-w", "--stdin", put=json.dumps(record) + "\n")
    with tempfile.TemporaryDirectory() as folder:
        index = {"GIT_INDEX_FILE": folder + "/index"}
        git(args.records, end, "read-tree", main, **index)
        git(args.records, end, "update-index", "--add", "--cacheinfo", "100644,%s,%s/%s" % (blob, task, file), **index)
        tree = git(args.records, end, "write-tree", **index)
    commit = git(args.records, end, "commit-tree", "-p", main, "-m", "%s %s" % (args.command, task), tree)
    git(args.records, end, "push", "origin", commit + ":refs/heads/main")


class AnyAnswer(urllib.request.HTTPErrorProcessor):
    """Takes an answer as it is, because an error or a redirect tells the time too."""

    def http_response(self, request, response):
        return response

    https_response = http_response


def github_time(end):
    """Return the time by GitHub's clock. A new address each time keeps the answer from being an old one in a cache."""
    address = os.environ.get("WARPURSE_CLOCK") or "https://github.com/robots.txt"
    try:
        with urllib.request.build_opener(AnyAnswer).open(
                address + "?" + secrets.token_hex(8), timeout=left(end)) as answer:
            now = time.strptime(answer.headers["Date"] or "", "%a, %d %b %Y %H:%M:%S GMT")
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise WentWrong("GitHub's clock didn't tell the time: %s" % error) from None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", now)


# Each command below makes one try and returns the exit code and answer. A push that didn't end well proves nothing, so
# it raises WentWrong.

def claim(args, new, end):
    main, files = look(args, end)
    mine = "claimed-%s.json" % new
    if "task.json" not in files:
        return 1, {"error": "no such task"}
    if mine in files and "finished-%s.json" % new not in files:  # an earlier push did arrive
        return 0, {"claim": new}
    if any(file.startswith("finished-") for file in files):
        return 3, {"refused": "finished"}
    if any(file.startswith("claimed-") for file in files):
        return 3, {"refused": "taken"}
    push(args, end, main, mine, {"at": github_time(end), "agent": args.agent})
    return 0, {"claim": new}


def alive(args, new, end):
    return add_to_claim(args, end, "alive", "alive-%s-%s.json" % (args.claim, new), {})


def finish(args, new, end):
    return add_to_claim(args, end, "finished", "finished-%s.json" % args.claim, {"commit": args.commit})


def add_to_claim(args, end, word, mine, details):
    main, files = look(args, end)
    if "claimed-%s.json" % args.claim not in files:
        return 1, {"error": "no such claim"}
    if "ended-%s.json" % args.claim in files:
        return 3, {"refused": "ended"}
    if mine in files:  # an earlier push did arrive, or an earlier finish, which may hold another commit
        path = "%s/%s/%s/%s" % (args.project, args.epic, args.task, mine)
        record = json.loads(git(args.records, end, "cat-file", "blob", "%s:%s" % (main, path)))
        if record.get("commit") == details.get("commit"):
            return 0, {word: args.claim}
    if "finished-%s.json" % args.claim in files:
        return 3, {"refused": "finished"}
    push(args, end, main, mine, {"at": github_time(end), **details})
    return 0, {word: args.claim}


def keep_trying(args, new, end):
    """Whatever goes wrong, a push that's turned away or a lost reply included, look again with the same random word."""
    while True:
        try:
            return args.once(args, new, end)
        except (WentWrong, OSError) as error:
            print("%s, so it looks again" % error, file=sys.stderr)
        time.sleep(random.random())


def main():
    parser = argparse.ArgumentParser(prog="warpurse")
    commands = parser.add_subparsers(dest="command", required=True)
    for once, options in ((claim, {"--agent": name}), (alive, {"--claim": token}),
                          (finish, {"--claim": token, "--commit": sha})):
        command = commands.add_parser(once.__name__)
        command.set_defaults(once=once)
        command.add_argument("--records", type=clone, required=True)
        for part in ("--project", "--epic", "--task"):
            command.add_argument(part, type=name, required=True)
        for option, kind in options.items():
            command.add_argument(option, type=kind, required=True)
    args, new = parser.parse_args(), secrets.token_hex(8)  # new names the record that this run adds
    try:
        code, answer = keep_trying(args, new, time.monotonic() + LIMIT)
    except GaveUp as error:
        print(error, file=sys.stderr)
        code, answer = 1, {"error": "gave up", "claim": getattr(args, "claim", new)}
    print(json.dumps(answer))
    return code


if __name__ == "__main__":
    sys.exit(main())
