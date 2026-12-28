"""One machine's part in a proof run. Started by the scratch repo's proof workflow."""

from __future__ import annotations

import os
import sys
import traceback

from proof import checks, install, probes
from proof.github import say


def main():
    machine, mode = int(os.environ["MACHINE"]), os.environ["MODE"]
    try:
        if mode in checks.MODES:
            return 0 if checks.main(machine, mode) else 1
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
