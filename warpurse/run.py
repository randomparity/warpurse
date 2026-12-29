"""Starts an agent, and shows signs of life for its claim while the agent runs. The spec is in specs/epic-7/tasks.md."""

import argparse
import json
import os
import pathlib
import signal
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # so that a folder called warpurse where the agent starts can't take its place

from warpurse.__main__ import clone, name, token  # noqa: E402

EVERY = 15 * 60  # seconds from the start of one sign of life to the start of the next
STUCK = 120  # seconds after which a sign without an answer is stopped
GRACE = 30  # seconds that an agent gets to end by itself
TICK = 0.2  # seconds between looks at what's running


class Sign:
    """One run of the alive command. It's in a session of its own, because Ctrl-C in the terminal is for the agent."""

    def __init__(self, args):
        # With -I, no file where the agent works can take the place of a Python module.
        words = [sys.executable, "-I", str(HERE / "__main__.py"), "alive", "--records", str(args.records),
                 "--project", args.project, "--epic", args.epic, "--task", args.task, "--claim", args.claim]
        self.end = time.monotonic() + STUCK
        try:
            self.child = subprocess.Popen(words, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        except OSError:  # the machine may be out of memory for a moment
            self.child = None

    def answer(self):
        """Return the command's answer, or nothing while there's none yet."""
        if self.child and self.child.poll() is None:
            if time.monotonic() < self.end:
                return None
            self.stop()
        try:
            return json.loads(self.child.stdout.read()) if self.child else {"error": "gave up"}
        except ValueError:
            return {"error": "gave up"}

    def stop(self):
        if self.child:
            self.child.kill()
            self.child.wait()


def family(pids):
    """Return these processes and everything they started that still runs, in whatever session it is."""
    try:
        listed = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout.split()
    except OSError:  # without ps, only the agent itself can be found
        listed = []
    found = list(pids)
    for parent in found:
        found += [int(pid) for pid, its in zip(listed[::2], listed[1::2])
                  if int(its) == parent and int(pid) not in found]
    return found


def tell(pids, what):
    """Send a signal to processes, and return those that are still there."""
    there = []
    for pid in pids:
        try:
            os.kill(pid, what)
            there.append(pid)
        except (ProcessLookupError, PermissionError):
            pass
    return there


def stop(agent):
    """Ask the agent and all it started to end, and end what's left after a while."""
    pids, end = tell(family([agent.pid]), signal.SIGTERM), time.monotonic() + GRACE
    while pids and time.monotonic() < end:
        time.sleep(TICK)
        agent.poll()
        pids = tell(pids, 0)  # one that's gone is left out for good, because its number may go to another process
    tell(family(pids), signal.SIGKILL)
    agent.wait()


def say(answer):
    print(json.dumps(answer), file=sys.stderr)


def launch(args):
    """Run the agent, and return the launcher's exit code."""
    asked = []  # the signals that asked the launcher to stop
    for what in signal.SIGTERM, signal.SIGHUP, signal.SIGINT:
        # What's ignored from the start stays so, for the agent too. nohup does that.
        if what == signal.SIGTERM or signal.getsignal(what) != signal.SIG_IGN:
            signal.signal(what, lambda number, _: asked.append(number))

    last, sign = time.monotonic(), Sign(args)
    while (answer := sign.answer()) is None and not asked:
        time.sleep(TICK)
    for what in signal.SIGINT, signal.SIGQUIT:  # from here on Ctrl-C and Ctrl-\ are for the agent
        if signal.getsignal(what) != signal.SIG_IGN:
            signal.signal(what, lambda *_: None)
    if asked:
        sign.stop()
        return 128 + asked[0]
    if "alive" not in answer:
        say(answer)
        return 3 if "refused" in answer else 1
    try:
        agent = subprocess.Popen(args.agent, close_fds=False)  # it may have been given open files
    except OSError:
        say({"error": "can't start the command"})
        return 1

    sign = refused = None
    while agent.poll() is None:
        if asked:
            stop(agent)
        elif sign and (answer := sign.answer()):
            sign, refused = None, answer.get("refused")
            if refused == "ended":
                stop(agent)
                say(answer)
                return 3
        elif not sign and not refused and time.monotonic() >= last + EVERY:
            last, sign = time.monotonic(), Sign(args)
        time.sleep(TICK)
    while sign and sign.answer() is None:
        time.sleep(TICK)
    return agent.returncode if agent.returncode >= 0 else 128 - agent.returncode


def main():
    parser = argparse.ArgumentParser(prog="run.py")
    parser.add_argument("--records", type=clone, required=True)
    for part in ("--project", "--epic", "--task"):
        parser.add_argument(part, type=name, required=True)
    parser.add_argument("--claim", type=token, required=True)
    parser.add_argument("agent", nargs="+", metavar="COMMAND", help="what starts the agent, after --")
    return launch(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
