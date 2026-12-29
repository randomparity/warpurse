"""One machine's part in a proof run. Started by the scratch repo's proof workflow."""

from __future__ import annotations

import email.utils
import os
import secrets
import sys
import time
import traceback
import urllib.error
import urllib.request

from proof import checks, hour, install, money, probes
from proof.github import say


# The first one's answer comes from a cache, with an old time in it.
CLOCKS = ("https://github.com/robots.txt", "https://github.com/robots.txt?RANDOM", "https://api.github.com/",
          "https://api.github.com/zen?RANDOM", "https://github.com/login?RANDOM")


def clock():
    """Print GitHub's time from each address, as this machine gets it, beside the machine's own."""
    for _ in range(4):
        for address in CLOCKS:
            address = address.replace("RANDOM", secrets.token_hex(8))
            began = time.time()
            try:
                answer = urllib.request.urlopen(urllib.request.Request(
                    address, method="HEAD", headers={"Cache-Control": "no-cache"}), timeout=20)
            except urllib.error.HTTPError as error:
                answer = error
            date = answer.headers["Date"]
            say("%s status %s, Date %s, %s seconds behind this machine, took %.2f" % (
                address, answer.status, date,
                date and round(time.time() - email.utils.parsedate_to_datetime(date).timestamp(), 1),
                time.time() - began))
        time.sleep(7)
    return True


def main():
    machine, mode = int(os.environ["MACHINE"]), os.environ["MODE"]
    try:
        if mode in checks.MODES:
            return 0 if checks.main(machine, mode) else 1
        if mode == "hour":
            return 0 if hour.main(machine) else 1
        if mode == "money":
            return 0 if money.main(machine) else 1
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
