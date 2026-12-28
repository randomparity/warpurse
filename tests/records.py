"""What the tests of epic 3's commands share: a clock, and a records repo on this machine with planted records."""

import http.server
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

ROOT = os.environ.get("WARPURSE_UNDER_TEST") or pathlib.Path(__file__).resolve().parent.parent
LIMIT = 100  # seconds for one command, which has to end by itself after 90
TASK = "toy/e1/t1/"
KILL = "#!/bin/sh\n[ ! -e sprung ] && %s || exit 0\ntouch sprung\nkill -9 $PPID\n"  # so no reply is ever sent
TRAPS = {  # scripts that the records repo runs, and each does its work once
    # In place of git-receive-pack, before it tells the command where main is.
    "land": ("land", '#!/bin/sh\ncd "$1" || exit\n[ -e sprung ] || { touch sprung; '
                     "git update-ref refs/heads/main refs/other/next; }\nexec git-receive-pack .\n"),
    # The same for eight copies. Each one's first push waits until all eight have looked, so the record beats all.
    "land on eight": ("land", '#!/bin/sh\ncd "$1" || exit\necho >> pushes\n'
                              'while [ "$(wc -l < pushes)" -lt 8 ]; do sleep 0.1; done\n'
                              'while [ "$(git rev-parse main)" = "$(git rev-parse refs/other/next^)" ]; do\n'
                              'git update-ref refs/heads/main refs/other/next refs/other/next^; done\n'
                              'touch sprung\nexec git-receive-pack .\n'),
    "drop before": ("hooks/pre-receive", KILL % "true"),
    "drop after": ("hooks/reference-transaction", KILL % '[ "$1" = committed ]')}


def stamp(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


class Clock(http.server.ThreadingHTTPServer):
    """Tells the time as GitHub does: in the Date header, and an old time when an address is asked again.
    It can stand still."""

    def __init__(self, ahead=0, silent=False, still=False):
        super().__init__(("127.0.0.1", 0), Answer)
        self.ahead, self.silent, self.told, self.repeated = ahead, silent, {}, False
        self.stopped = still and int(time.time()) + ahead
        self.address = "http://127.0.0.1:%d/robots.txt" % self.server_port
        threading.Thread(target=self.serve_forever, args=(0.05,), daemon=True).start()

    def server_close(self):
        self.shutdown()
        super().server_close()

    def now(self):
        return self.stopped or time.time() + self.ahead


class Answer(http.server.BaseHTTPRequestHandler):
    """It has no pages, so its status is always an error, but every answer has a Date."""

    def date_time_string(self, timestamp=None):
        if self.server.silent:
            threading.Event().wait()
        self.server.repeated |= self.path in self.server.told
        return super().date_time_string(self.server.told.setdefault(self.path, self.server.now()))

    def log_message(self, *args):
        pass


class Records:
    """A records repo, called hub, and a clone of it for the commands."""

    def __init__(self, top, clock):
        self.hub, self.seed, self.clone, self.clock = top / "hub", top / "seed", top / "clone", clock
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", WARPURSE_CLOCK=clock.address)
        self.env.update((who + what, "t@t") for who in ("GIT_AUTHOR_", "GIT_COMMITTER_") for what in ("NAME", "EMAIL"))
        self.git(top, "init", "-q", "--bare", "-b", "main", str(self.hub))
        for folder in self.seed, self.clone:
            self.git(top, "init", "-q", "-b", "main", str(folder))
            self.git(folder, "remote", "add", "origin", str(self.hub))

    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, text=True,
                              stdout=subprocess.PIPE).stdout.strip()

    def plant(self, records, ref="refs/heads/main"):
        """Add records in one commit, and return it. A number in a record means that many minutes ago."""
        for path, record in records.items():
            (self.seed / path).parent.mkdir(parents=True, exist_ok=True)
            (self.seed / path).write_text(json.dumps({key: value if isinstance(value, str) else stamp(
                self.clock.now() - 60 * value) for key, value in record.items()}) + "\n")
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-q", "-m", "planted")
        self.git(self.seed, "push", "-q", "origin", "HEAD:" + ref)
        return self.git(self.seed, "rev-parse", "HEAD")

    def trap(self, name, records=None):
        """At the command's first push, drop the connection before or after it arrives, or land records just before it
        connects. Return the commit that lands."""
        file, text = TRAPS[name]
        (self.hub / file).write_text(text)
        (self.hub / file).chmod(0o755)
        if records:
            self.git(self.clone, "config", "remote.origin.receivepack", "'%s'" % (self.hub / file))
            return self.plant(records, "refs/other/next")

    def run(self, command, *options, clone=None):
        """Run one command, and return its exit code, its answer and what else it said."""
        words = [sys.executable, "-m", "warpurse", command, "--records", str(clone or self.clone), "--project=toy",
                 "--epic=e1", "--task=t1", *options]
        try:
            ran = subprocess.run(words, cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=LIMIT)
        except subprocess.TimeoutExpired:
            return None, "an endless run, stopped after %d seconds" % LIMIT, ""
        return ran.returncode, ran.stdout.strip(), ran.stderr

    def commits(self, since):
        """What each commit pushed after another one did to the hub's files, on any branch: a list for each."""
        if since not in self.git(self.hub, "rev-list", "main").split():
            return [["main lost a commit"]]
        log = self.git(self.hub, "log", "--all", "--reverse", "-m", "--format=%x00", "--name-status", "--not", since)
        return [commit.strip().replace("\t", " ").split("\n") for commit in log.split("\0")[1:]]

    def added(self, since):
        """The same as one text, such as "A toy/e1/t1/task.json"."""
        return "\n".join(line for commit in self.commits(since) for line in commit)

    def read(self, path):
        return json.loads(self.git(self.hub, "show", "main:" + path))
