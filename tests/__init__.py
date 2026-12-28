import os

os.environ["GIT_CONFIG_GLOBAL"] = os.devnull  # the owner's own settings, such as signed commits, slow the tests down
