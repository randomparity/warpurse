"""A stand-in for an agent in the hour that epic 7 plays. It starts a second process in a session of its own, waits for
the file "finish" in its folder, finishes its task, prints that command's exit code and ends with code 7. The spec is
in specs/epic-7/tasks.md."""

import os
import pathlib
import subprocess
import sys
import time

CODE = 7  # what the stand-in ends with, so that its code can't be mistaken for the launcher's


def main(who, folder, *command):
    """command is the whole finish command. The second process gets it too, but only waits."""
    folder = pathlib.Path(folder)
    second = who == "agent" and subprocess.Popen([sys.executable, __file__, "second", str(folder), *command],
                                                 start_new_session=True)
    (folder / (who + ".new")).write_text(str(os.getpid()))
    (folder / (who + ".new")).rename(folder / (who + ".pid"))
    while not (folder / "finish").exists():
        time.sleep(0.2)
    if second:
        second.wait()
        print("finish ended with %d" % subprocess.run(command, stdin=subprocess.DEVNULL).returncode)
        return CODE
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
