import os

os.environ["GIT_CONFIG_GLOBAL"] = os.devnull  # the owner's own settings, such as signed commits, slow the tests down
if "WARPURSE_CLOCK" not in os.environ:  # so that no test needs the internet
    from tests.records import Clock
    os.environ["WARPURSE_CLOCK"] = Clock().address
