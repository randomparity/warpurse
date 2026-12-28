"""Put this version's fixed files on the scratch repo's main, as setup did, so the owner needn't run it again.

It can't change the rules, the keys, the environment or allowed.json.
"""

from __future__ import annotations

import os
import tempfile

from proof.github import Clone, say
from scratch import setup


def install(clone):
    """Return the names that changed. A refused push raises."""
    clone.must("checkout", "-q", "-B", "install", "origin/main")
    changed = []
    for name in setup.FILE_NAMES:
        wanted, here = (setup.FILES / name).read_bytes(), clone.path / name
        if not here.exists() or here.read_bytes() != wanted:
            here.parent.mkdir(parents=True, exist_ok=True)
            here.write_bytes(wanted)
            clone.must("add", name)
            changed.append(name)
    if changed:
        clone.must("commit", "-q", "-m", "chore: update " + ", ".join(changed))
        clone.must("push", "-q", "origin", "HEAD:refs/heads/main")
    return changed


def main():
    with tempfile.TemporaryDirectory() as folder:
        clone = Clone(os.path.join(folder, "install"), os.environ["GITHUB_REPOSITORY"],
                      key=os.environ["BATCH_KEY"], token=os.environ["GITHUB_TOKEN"])
        say("fixed files updated: " + (", ".join(install(clone)) or "none"))
