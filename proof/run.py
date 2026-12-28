"""One machine's part in a proof run. Started by the scratch repo's proof workflow."""

from __future__ import annotations

import os
import sys

from proof import install, probes
from proof.github import say


def main():
    machine, mode = int(os.environ["MACHINE"]), os.environ["MODE"]
    if mode != "probes":
        say("unknown mode: " + mode)
        return 1
    if machine:
        say("the probes need one machine, so this one has nothing to do")
        return 0
    install.main()  # first, so a wrong fixed file can be corrected even when a probe breaks
    return 0 if probes.main() else 1


if __name__ == "__main__":
    sys.exit(main())
