"""One machine's part in a proof run. Started by the scratch repo's proof workflow."""

from __future__ import annotations

import os
import sys
import time
import traceback
import urllib.error
import urllib.request

from proof import checks, install, probes
from proof.github import say


CLOCK = "https://github.com/robots.txt"


def clock():
    """Print GitHub's time, as this machine gets it, beside the machine's own."""
    found = 0
    for _ in range(3):
        try:
            answer = urllib.request.urlopen(urllib.request.Request(
                CLOCK, method="HEAD", headers={"Cache-Control": "no-cache"}), timeout=20)
        except urllib.error.HTTPError as error:
            answer = error
        found += bool(answer.headers["Date"])
        say("status %s, Date %s, Age %s, this machine %s" % (answer.status, answer.headers["Date"], answer.headers["Age"],
                                                             time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())))
        time.sleep(2)
    return found == 3


def main():
    machine, mode = int(os.environ["MACHINE"]), os.environ["MODE"]
    try:
        if mode in checks.MODES:
            return 0 if checks.main(machine, mode) else 1
        if mode == "clock":
            return 0 if machine or clock() else 1
        if mode != "probes":
            say("unknown mode: " + mode)
            return 1
        if machine:
            say("the probes need one machine, so this one has nothing to do")
            return 0
        install.main()  # first, so a wrong fixed file can be corrected even when a probe breaks
        return 0 if probes.main() else 1
    except Exception:  # printed here, because a crash's own words can hold an address with the token
        say(traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
