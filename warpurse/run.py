"""Starts an agent, and shows signs of life for its claim while the agent runs. If the claim has an amount, it also
holds the agent to it and writes down what the agent cost. The specs are in specs/epic-7/tasks.md and
specs/epic-8/tasks.md."""

import argparse
import contextlib
import decimal
import json
import math
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # so that a folder called warpurse where the agent starts can't take its place

from warpurse.__main__ import clone, name, token  # noqa: E402

EVERY = 15 * 60  # seconds from the start of one sign of life to the start of the next
STUCK = 120  # seconds after which a sign without an answer is stopped
GRACE = 30  # seconds that an agent gets to end by itself
TICK = 0.2  # seconds between looks at what's running
# Claude Code's options that would replace the limit or the output, add an earlier cost, or work on out of reach.
BARRED = {"--max-budget-usd", "--output-format", "--input-format", "--resume", "-r", "--continue", "-c", "--from-pr",
          "--teleport", "--bg", "--background", "--cloud", "--remote", "--environment"}
# Claude Code's counts of what a run used.
TOKENS = "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"


def clocks():
    """Return the time by two clocks. The first stands still while the machine sleeps, and the second can be set."""
    return time.monotonic(), time.time()


class Sign:
    """One run of the alive command, or of another one for the claim. It's in a session of its own, because Ctrl-C in
    the terminal is for the agent."""

    def __init__(self, args, command="alive", *more):
        # With -I, no file where the agent works can take the place of a Python module.
        words = [sys.executable, "-I", str(HERE / "__main__.py"), command, "--records", str(args.records),
                 "--project", args.project, "--epic", args.epic, "--task", args.task, "--claim", args.claim, *more]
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

    def wait(self, asked=()):
        """Wait for the command's answer and return it, or nothing if the launcher is asked to stop first."""
        while (answer := self.answer()) is None and not asked:
            time.sleep(TICK)
        return answer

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


def limit(agent, cents):
    """Return the agent's command with nine tenths of the amount as its limit, or nothing if it can't be limited."""
    program, *words = agent
    most = cents * 9 // 10 if type(cents) is int else 0  # true isn't an amount
    if most < 1 or os.path.basename(program) != "claude" or not {"-p", "--print"} & set(words):
        return None
    for word in words:
        if word.split("=")[0] in BARRED or len(word) > 2 and re.match(r"-\w", word):  # -pc is -p and -c
            return None
    return [program, "--max-budget-usd", "%d.%02d" % divmod(most, 100), "--output-format", "json", *words]


def show(output):
    """Print what the agent wrote to this file, and return it."""
    # This doesn't move the file's position, because a process that the agent left behind may still write there.
    text = os.pread(output.fileno(), os.fstat(output.fileno()).st_size, 0)
    with contextlib.suppress(OSError), open(1, "wb", closefd=False) as stdout:  # nobody may be reading any more
        stdout.write(text)
    return text


def read_cost(text):
    """Return the cost in Claude Code's output, in cents and rounded up, or nothing if there's none."""
    try:
        told = json.loads(text, parse_float=decimal.Decimal)  # as it's written, because 2.2 as a float makes 221 cents
    except ValueError:
        return None
    results = []
    if isinstance(told, list):
        results = [message for message in told if isinstance(message, dict) and message.get("type") == "result"]
        told = results[-1] if results else None
    dollars = told.get("total_cost_usd") if isinstance(told, dict) else None
    if type(dollars) not in (int, decimal.Decimal):  # NaN and Infinity are floats here, and true isn't a cost
        return None
    if dollars == 0:
        return 0 if unanswered(told, results) else None
    return math.ceil(dollars * 100) if dollars > 0 else None


def unanswered(told, results):
    """Whether no model answered, for example without a sign-in. A crash may report a cost of zero too, but not as a
    success, and an answer that broke off halfway leaves tokens."""
    usage = told.get("usage")
    return (told.get("subtype") == "success" and told.get("modelUsage") == {} and isinstance(usage, dict)
            and all(type(usage.get(kind)) is int and usage[kind] == 0 for kind in TOKENS)
            and all(result.get("total_cost_usd") == 0 for result in results))


def launch(args):
    """Run the agent, and return the launcher's exit code."""
    asked = []  # the signals that asked the launcher to stop
    for what in signal.SIGTERM, signal.SIGHUP, signal.SIGINT:
        # What's ignored from the start stays so, for the agent too. nohup does that.
        if what == signal.SIGTERM or signal.getsignal(what) != signal.SIG_IGN:
            signal.signal(what, lambda number, _: asked.append(number))

    last, sign = clocks(), Sign(args)
    answer, command, output = sign.wait(asked), args.agent, None
    if answer and "cents" in answer and not asked:
        command = limit(args.agent, answer["cents"])
        if not command:
            say({"error": "can't limit this command"})
            return 1
        if not shutil.which(command[0]):
            say({"error": "can't start the command"})
            return 1
        output = tempfile.TemporaryFile()  # a pipe would fill up, or stay open for a process that's left behind
        sign = Sign(args, "start")
        answer = sign.wait(asked)
    for what in signal.SIGINT, signal.SIGQUIT:  # from here on Ctrl-C and Ctrl-\ are for the agent
        if signal.getsignal(what) != signal.SIG_IGN:
            signal.signal(what, lambda *_: None)
    if asked:
        sign.stop()
        return 128 + asked[0]
    if "alive" not in answer and "started" not in answer:
        say(answer)
        return 3 if "refused" in answer else 1
    try:
        agent = subprocess.Popen(command, stdout=output, close_fds=False)  # it may have been given open files
    except OSError:
        say({"error": "can't start the command"})
        return 1

    sign = refused = None
    stopped = False
    while agent.poll() is None:
        if asked:
            stop(agent)
            stopped = True
        elif sign and (answer := sign.answer()):
            sign, refused = None, answer.get("refused")
            if refused == "ended":
                stop(agent)
                if output:
                    show(output)
                say(answer)
                return 3
        elif not sign and not refused and any(now >= then + EVERY for now, then in zip(clocks(), last)):
            last, sign = clocks(), Sign(args)
        time.sleep(TICK)
    text = show(output) if output else None
    if sign:
        sign.wait()
    if output and not stopped:
        cents = read_cost(text)
        answer = Sign(args, "spent", "--cents", str(cents)).wait() if cents is not None else {
            "error": "no cost, so the whole amount stays charged"}
        if "spent" not in answer:
            say(answer)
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
