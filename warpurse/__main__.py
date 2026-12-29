"""Claims a task so that only one run gets it, shows that the run is alive, and finishes the task for good.
The spec is in specs/epic-3/tasks.md."""

import argparse
import calendar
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
SILENT = 60 * 60  # seconds without a sign of life, after which another agent may take the task
TIME = "%Y-%m-%dT%H:%M:%SZ"  # how every record gives its time, so times sort as text
# So that no hook adds to a commit, and no colour hides what became of a push.
SETTINGS = ("-c", "core.hooksPath=/dev/null", "-c", "color.push=false", "-c", "color.transport=false")
# Any of these would send git to a folder other than the clone, to other branches, or to another clone's settings.
STRAY = ("GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
         "GIT_NAMESPACE", "GIT_CONFIG")
NOTE = "refs/warpurse/main"  # where GitHub's main was at the last look, so git doesn't download it all again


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
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                             encoding=sys.getfilesystemencoding(), errors="surrogateescape")  # any byte comes back
    try:
        said, warned = child.communicate(put, timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        raise WentWrong("git took too long") from None
    sys.stderr.write(warned)
    if child.returncode:
        raise WentWrong("git %s failed" % args[0])
    return said.strip()


def origin(args, end):
    """Return a new name for the clone's origin, and git settings that give it all of origin's own but those that move
    the clone's branches or choose what to push. They go in the environment, because others can read a command line."""
    name, kept = "warpurse-" + secrets.token_hex(8), {}
    for entry in git(args.records, end, "config", "-z", "--list").split("\0")[:-1]:
        key, given, value = entry.partition("\n")
        word = key.removeprefix("remote.origin.")
        if word != key and word not in ("fetch", "push", "mirror"):
            kept.setdefault(word, []).append(value if given else "true")  # a word alone means true
    if not {"url", "vcs"} & set(kept):  # git also knows an origin from the file .git/remotes/origin
        kept["url"] = [git(args.records, end, "ls-remote", "--get-url", "origin")]
    # This variable is how git hands on what -c gives it. Git before 2.31 knows no other that can hold settings.
    settings = [os.environ.get("GIT_CONFIG_PARAMETERS", "")]
    settings += ["'%s'" % ("remote.%s.%s=%s" % (name, word, value)).replace("'", "'\\''")
                 for word, values in kept.items() for value in values]
    return name, {"GIT_CONFIG_PARAMETERS": " ".join(settings).strip()}


def look(args, end):
    """Fetch GitHub's main, and return its commit and the names of the task's files there."""
    github, settings = origin(args, end)
    git(args.records, end, "fetch", "-q", github, "refs/heads/main", **settings)
    main = git(args.records, end, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
    try:
        git(args.records, end, "update-ref", "--no-deref", NOTE, main)
    except WentWrong:
        pass  # the note only saves time
    task = "%s/%s/%s/" % (args.project, args.epic, args.task)
    paths = git(args.records, end, "ls-tree", "--name-only", main, "--", task).splitlines()
    return main, [path.removeprefix(task) for path in paths]


def read(args, end, main, file):
    """Return one of the task's records, or an empty one if it isn't a JSON object."""
    path = "%s/%s/%s/%s" % (args.project, args.epic, args.task, file)
    try:
        record = json.loads(git(args.records, end, "cat-file", "blob", "%s:%s" % (main, path)))
    except ValueError:
        return {}
    return record if isinstance(record, dict) else {}


def push(args, end, main, records):
    """Add records to the task in one commit, right on top of main. The clone's own index may hold work, so this uses
    another."""
    task = "%s/%s/%s" % (args.project, args.epic, args.task)
    with tempfile.TemporaryDirectory() as folder:
        index = {"GIT_INDEX_FILE": folder + "/index"}
        git(args.records, end, "read-tree", main, **index)
        for file, record in records.items():
            blob = git(args.records, end, "hash-object", "-w", "--stdin", put=json.dumps(record) + "\n")
            entry = "100644,%s,%s/%s" % (blob, task, file)
            git(args.records, end, "update-index", "--add", "--cacheinfo", entry, **index)
        tree = git(args.records, end, "write-tree", **index)
    commit = git(args.records, end, "commit-tree", "-p", main, "-m", "%s %s" % (args.command, task), tree)
    github, settings = origin(args, end)
    git(args.records, end, "push", "--no-follow-tags", "--no-recurse-submodules", github, commit + ":refs/heads/main",
        **settings)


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
    return time.strftime(TIME, now)


def seconds(text):
    """Return a record's time as a number, or nothing if it can't be read."""
    try:
        parsed = time.strptime(text, TIME)
    except (TypeError, ValueError):
        return None
    return calendar.timegm(parsed) if time.strftime(TIME, parsed) == text else None  # strptime takes 9:5:1 too


def last_sign(args, end, main, files, old):
    """Return the time of a claim's last sign of life, or nothing if any of its times can't be read."""
    times = [read(args, end, main, file).get("at") for file in files
             if file == "claimed-%s.json" % old or file.startswith("alive-%s-" % old)]
    return None if None in map(seconds, times) else max(times, default=None)


# Each command below makes one try and returns the exit code and answer. A push that didn't end well proves nothing, so
# it raises WentWrong.

def claim(args, new, end):
    main, files = look(args, end)
    mine = "claimed-%s.json" % new
    if "task.json" not in files:
        return 1, {"error": "no such task"}
    if mine in files and not {"finished-%s.json" % new, "ended-%s.json" % new} & set(files):  # an earlier push arrived
        return 0, {"claim": new}
    if any(file.startswith("finished-") for file in files):
        return 3, {"refused": "finished"}
    claims = [file[len("claimed-"):-len(".json")] for file in files if file.startswith("claimed-")]
    signs = {old: last_sign(args, end, main, files, old) for old in claims if "ended-%s.json" % old not in files}
    if None in signs.values():
        return 3, {"refused": "taken"}
    now = github_time(end)
    if any(seconds(now) - seconds(last) < SILENT for last in signs.values()):
        return 3, {"refused": "taken"}
    ends = {"ended-%s.json" % old: {"at": now, "silent_since": last, "by": new} for old, last in signs.items()}
    push(args, end, main, {mine: {"at": now, "agent": args.agent}, **ends})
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
    # An earlier push did arrive, or an earlier finish, which may hold another commit.
    if mine in files and read(args, end, main, mine).get("commit") == details.get("commit"):
        return 0, {word: args.claim}
    if "finished-%s.json" % args.claim in files:
        return 3, {"refused": "finished"}
    push(args, end, main, {mine: {"at": github_time(end), **details}})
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
