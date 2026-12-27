#!/usr/bin/env python3
"""Clear the history of the current user, the caches of the kernel and the free disk space.

This script should be run as a normal user. Uses sudo for the steps that require root privileges.
"""

import os
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.maintenance import __main__ as maintenance
from agx_scripts.maintenance import disks
from agx_scripts.utils.run import run_interactive


def main() -> None:
    """Clear the history."""
    # This also clears the Bash history.
    maintenance.main(["--bleachbit-only"])

    # https://askubuntu.com/a/155777/
    # https://www.tecmint.com/clear-ram-memory-cache-buffer-and-swap-space-on-linux/
    os.sync()
    run_interactive(["sysctl", "vm.drop_caches=3"], sudo=True)

    disks.trim()


if __name__ == "__main__":
    main()
