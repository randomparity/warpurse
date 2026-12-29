"""Claims a task so that only one run gets it, shows that the run is alive, and finishes the task for good. In an epic
with a budget it also sets the task's amount aside, lets one launcher start, and writes down what the run cost.
The specs are in specs/epic-3/tasks.md and specs/epic-8/tasks.md."""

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
# For the push alone, so that it moves none of the clone's branches afterwards, whatever the clone's own fetch setting.
# Git ignores the second without the first when the clone stores GitHub's main under another name.
PUSH_SETTINGS = ("-c", "remote.origin.fetch=refs/heads/main:refs/remotes/origin/main",
                 "-c", "remote.origin.fetch=^refs/heads/main")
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


def cents(text):
    if not re.fullmatch("[0-9]+", text):
        raise argparse.ArgumentTypeError("use a whole number of cents, zero or more")
    return int(text)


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


def git(folder, end, *args, put=None, settings=(), **more):
    """Run git and return its output, or raise if it failed. After too long it's killed with all it started."""
    timeout = left(end)
    env = {name: value for name, value in os.environ.items() if name not in STRAY}
    env.update(more, LC_ALL="C", GIT_DIR=str(folder / ".git"), GIT_WORK_TREE=str(folder))  # or git may pick another
    child = subprocess.Popen(["git", *SETTINGS, *settings, *args], cwd=folder, env=env, stdin=subprocess.PIPE,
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
    # The clone's own fetch setting could make this move one of its branches.
    git(args.records, end, "fetch", "-q", "--refmap=+refs/heads/main:refs/remotes/origin/main", "origin",
        "refs/heads/main")
    main = git(args.records, end, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
    task = "%s/%s/%s/" % (args.project, args.epic, args.task)
    paths = git(args.records, end, "ls-tree", "--name-only", main, "--", task).splitlines()
    return main, [path.removeprefix(task) for path in paths]


def parse(text):
    """Return a record, or an empty one if it isn't a JSON object."""
    try:
        record = json.loads(text)
    except ValueError:
        return {}
    return record if isinstance(record, dict) else {}


def read(args, end, main, file):
    """Return one of the task's records."""
    path = "%s/%s/%s/%s" % (args.project, args.epic, args.task, file)
    return parse(git(args.records, end, "cat-file", "blob", "%s:%s" % (main, path)))


def read_amounts(args, end, main):
    """Return the epic's budget, this task's amount and what each claim in the epic has used, in cents. An amount that
    can't be read is None. Without a budget there are no amounts."""
    epic, blobs = "%s/%s/" % (args.project, args.epic), {}
    for entry in git(args.records, end, "ls-tree", "-r", "-z", main, "--", epic).split("\0")[:-1]:
        about, path = entry.split("\t", 1)
        blobs[path.removeprefix(epic)] = about.split()[2]
    if "epic.json" not in blobs:
        return []
    needed = ["epic.json", args.task + "/task.json"]
    for path in blobs:
        task, _, file = path.partition("/")
        if file.startswith("claimed-"):
            cost = "%s/spent-%s" % (task, file.removeprefix("claimed-"))
            needed.append(cost if cost in blobs else path)
    word = secrets.token_hex(8)  # git prints it before each record, and no record can hold it
    said = git(args.records, end, "cat-file", "--batch=" + word, put="".join(blobs[path] + "\n" for path in needed))
    texts = said.split(word)[1:]
    if len(texts) != len(needed):
        raise WentWrong("git didn't find every record")
    amounts = [parse(text).get("cents") for text in texts]
    return [amount if type(amount) is int and amount >= 0 else None for amount in amounts]  # true isn't an amount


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
    # The clone's settings can make git push its tags too, or push nothing and still report success.
    git(args.records, end, "push", "--no-follow-tags", "--no-recurse-submodules", "origin",
        commit + ":refs/heads/main", settings=PUSH_SETTINGS)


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
    amounts = read_amounts(args, end, main)
    if None in amounts:
        return 1, {"error": "unreadable budget"}
    if amounts and sum(amounts[1:]) > amounts[0]:
        return 3, {"refused": "budget"}
    aside = {"cents": amounts[1]} if amounts else {}
    ends = {"ended-%s.json" % old: {"at": now, "silent_since": last, "by": new} for old, last in signs.items()}
    push(args, end, main, {mine: {"at": now, "agent": args.agent, **aside}, **ends})
    return 0, {"claim": new}


def alive(args, new, end):
    return add_to_claim(args, end, "alive", "alive-%s-%s.json" % (args.claim, new), {}, ("ended",), ("finished",))


def finish(args, new, end):
    return add_to_claim(args, end, "finished", "finished-%s.json" % args.claim, {"commit": args.commit}, ("ended",))


def start(args, new, end):
    return add_to_claim(args, end, "started", "started-%s.json" % args.claim, {"by": new}, ("ended", "finished", "spent"))


def spent(args, new, end):
    return add_to_claim(args, end, "spent", "spent-%s.json" % args.claim, {"cents": args.cents})


def add_to_claim(args, end, word, mine, details, before=(), after=()):
    """Add a record to a claim, unless it's there. The claim is refused if it has one of the records named in before,
    or in after when the new record isn't there yet."""
    main, files = look(args, end)
    if "claimed-%s.json" % args.claim not in files:
        return 1, {"error": "no such claim"}
    for state in before:
        if "%s-%s.json" % (state, args.claim) in files:
            return 3, {"refused": state}
    answer = {word: args.claim}
    if word == "alive":
        record = read(args, end, main, "claimed-%s.json" % args.claim)
        if "cents" in record:  # told as it is, because an amount that can't be read doesn't mean that there's no limit
            answer["cents"] = record["cents"]
    if mine in files:  # an earlier push did arrive, or somebody else's, which may hold something else
        held = read(args, end, main, mine)
        # As text, because 1 would equal true.
        return (0, answer) if json.dumps(held | details) == json.dumps(held) else (3, {"refused": word})
    for state in after:
        if "%s-%s.json" % (state, args.claim) in files:
            return 3, {"refused": state}
    push(args, end, main, {mine: {"at": github_time(end), **details}})
    return 0, answer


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
                          (finish, {"--claim": token, "--commit": sha}), (start, {"--claim": token}),
                          (spent, {"--claim": token, "--cents": cents})):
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
