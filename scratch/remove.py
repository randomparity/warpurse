#!/usr/bin/env python3
"""Delete the two scratch repos that setup.py made, with their keys and secrets."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from scratch import setup  # noqa: E402


def take_down(gh, ask, assume_yes):
    setup.need_scopes(gh, ["repo", "delete_repo"])
    login = gh.api("GET", "user")["login"]
    names = [("%s/%s" % (login, setup.PUBLIC_NAME), False), ("%s/%s" % (login, setup.CLAIMS_NAME), True)]
    found = [name for name, private in names if setup.owned_repo(gh, name, private)]
    if not found:
        print("There is nothing to remove.")
        return
    print("This deletes, for good: " + " and ".join(found))
    if not assume_yes and ask("Type delete to go on: ").strip() != "delete":
        raise setup.Stop("Stopped. Nothing was deleted.")
    for name in found:
        gh.api("DELETE", "repos/" + name)
        print("Deleted " + name)


def main(argv=None, gh=None, ask=input):
    return setup.run(take_down, argv, gh, ask, "Delete the two Warpurse scratch repos.")


if __name__ == "__main__":
    sys.exit(main())
