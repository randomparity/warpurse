"""A small claim step to try checks 1 to 3 on. It isn't Warpurse, only what the contract in task 2 asks for.

STAND_IN_WRONG names one thing that it then does wrong, and a check has to notice.
"""

import argparse
import calendar
import json
import os
import pathlib
import random
import subprocess
import sys
import time

WRONG = os.environ.get("STAND_IN_WRONG", "")
RECORDS = None


def git(*args):
    done = subprocess.run(["git", *args], cwd=RECORDS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    sys.stderr.write(done.stdout)
    return done.returncode == 0


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def age(stamp):
    return time.time() - calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


def read():
    return {str(path.relative_to(RECORDS)): json.loads(path.read_text()) for path in RECORDS.rglob("*.json")}


def settle(plan):
    """Look, decide and push, and start over whenever the push is turned away."""
    said = None
    for _ in range(100):
        if said and WRONG == "doesn't look again":
            git("pull", "-q", "--rebase", "origin", "main")
        else:
            git("fetch", "-q", "origin")
            git("reset", "-q", "--hard", "origin/main")
            files, said = plan(read())
            for name, fields in files.items():
                (RECORDS / name).write_text(json.dumps(fields) + "\n")
            if not files:
                return said
            git("add", "-A")
            git("commit", "-q", "-m", "stand-in: add records")
        if git("push", "origin", "HEAD:refs/heads/main"):
            return said
        time.sleep(random.random() / 2)
    return {"refused": "busy"}


def claims(records):
    """Every claim: its task's folder, its token, whether it's over, its last sign of life and the money it uses."""
    found = []
    for path, claimed in records.items():
        task, _, name = path.rpartition("/")
        if name.startswith("claimed-"):
            token = name[len("claimed-"):-len(".json")]
            ended, finished = (records.get("%s/%s-%s.json" % (task, kind, token)) for kind in ("ended", "finished"))
            beats = [fields["at"] for other, fields in records.items()
                     if other.startswith("%s/beat-%s-" % (task, token))]
            if WRONG == "ignores signs of life":
                beats = []
            usd = finished["usd"] if finished and WRONG != "charges finished claims in full" else claimed["usd"]
            if (ended or finished) and WRONG == "counts only open claims":
                usd = 0
            forever = beats and WRONG == "one sign of life is enough"
            found.append({"task": task, "token": token, "ended": ended, "finished": finished, "usd": usd,
                          "age": 0 if forever or ended or finished else age(max([claimed["at"]] + beats))})
    return found


def claim(args, records):
    epic = "%s/%s" % (args.project, args.epic)
    task, limits, every = "%s/%s" % (epic, args.task), records[args.project + "/limits.json"], claims(records)
    mine = [c for c in every if c["task"] == task]
    silent = [c for c in (every if WRONG == "ends every silent claim" else mine) if c["age"] > limits["silent_seconds"]]
    files = {"%(task)s/ended-%(token)s.json" % c: {"at": now(), "why": "silent", "usd": c["usd"]} for c in silent}
    if any(not c["ended"] and c not in silent for c in mine):
        return files, {"refused": "taken"}
    if len(mine) >= 2 and WRONG != "allows a third try":
        return files, {"refused": "tries"}
    usd = 0 if WRONG == "claims for nothing" else records[task + "/task.json"]["usd"]
    for place, limit in ((epic, records[epic + "/epic.json"]), (args.project, limits)):
        if place == args.project and WRONG == "ignores the project's limit":
            continue
        inside = (epic if WRONG == "counts one epic only" else place) + "/"
        if sum(fields["minutes"] for path, fields in records.items()
               if path.startswith(inside) and "/minutes-" in path) >= limit["minutes"]:
            return files, {"refused": "minutes"}
        if sum(c["usd"] for c in every if c["task"].startswith(inside)) + usd > limit["usd"]:
            return files, {"refused": "money"}
    token = os.urandom(6).hex()
    files["%s/claimed-%s.json" % (task, token)] = {"at": now(), "agent": args.agent, "usd": usd, "try": len(mine) + 1}
    if WRONG == "rewrites a record":
        files[task + "/task.json"] = {"usd": usd, "claim": token}
    return files, {"claim": token}


def beat_or_finish(args, records):
    mine = next(c for c in claims(records) if c["token"] == args.claim)
    late = args.command == "finish" and WRONG == "accepts a late finish"
    if mine["finished"] or mine["ended"] and not late:
        return {}, {"refused": "ended"}
    if args.command == "beat":
        path = "%s/beat-%s-%d.json" % (mine["task"], args.claim, time.time() * 1000)
        return {path: {"at": now()}}, {"beat": args.claim}
    return {"%s/finished-%s.json" % (mine["task"], args.claim): {
        "at": now(), "usd": float(args.spent), "commit": args.commit, "pull": int(args.pull)}}, {"finished": args.claim}


def main():
    global RECORDS
    parser = argparse.ArgumentParser(prog="warpurse")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, options in (("claim", "records project epic task agent"), ("beat", "records claim"),
                          ("finish", "records claim spent commit pull")):
        command = commands.add_parser(name)
        for option in options.split():
            command.add_argument("--" + option, required=True)
    args = parser.parse_args()
    RECORDS = pathlib.Path(args.records)
    said = settle(lambda records: (claim if args.command == "claim" else beat_or_finish)(args, records))
    print(json.dumps(said))
    return 3 if "refused" in said else 0


if __name__ == "__main__":
    sys.exit(main())
