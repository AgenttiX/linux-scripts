#!/usr/bin/env python3
"""Install the software that requires root privileges.

This is called by install.py with sudo. As sudo does not preserve XDG_CURRENT_DESKTOP,
the desktop environment should be given with --desktop-env.
"""

import argparse
import logging
import pathlib
import sys

# Allow running this file directly as a script.
# The repository directory has to be first, as this directory contains install.py, which would shadow the package.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from install import (
    apparmor,
    apt_packages,
    apt_sources,
    snap,
    utils,
)

logger: logging.Logger = logging.getLogger(__name__)


def main() -> None:
    """Install the software that requires root privileges."""
    parser = argparse.ArgumentParser(description=__doc__)
    utils.add_common_args(parser)
    parser.add_argument("--sources", action="store_true", help="Configure the apt repositories first")
    args = parser.parse_args()
    utils.setup_logging()
    utils.require_root()

    info = utils.SystemInfo.detect(args.desktop_env)
    if utils.command_exists("apt"):
        if args.sources:
            apt_sources.setup_sources(info, assume_yes=args.yes)
        apt_packages.install_packages(info, assume_yes=args.yes)
    snap.install_snaps(info)
    apparmor.fix_unprivileged_userns()


if __name__ == "__main__":
    main()
