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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import (
    apparmor,
    apt_packages,
    apt_sources,
    snap,
    utils,
)
from agx_scripts.utils.logging import setup_console_logging
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.root import require_root

logger: logging.Logger = logging.getLogger(__name__)


def main() -> None:
    """Install the software that requires root privileges."""
    parser = argparse.ArgumentParser(description=__doc__)
    utils.add_common_args(parser)
    parser.add_argument("--sources", action="store_true", help="Configure the apt repositories first")
    args = parser.parse_args()
    setup_console_logging()
    require_root()

    info = utils.SystemInfo.detect(args.desktop_env)
    if command_exists("apt"):
        if args.sources:
            apt_sources.setup_sources(info, assume_yes=args.yes)
        apt_packages.install_packages(info, assume_yes=args.yes)
    snap.install_snaps(info)
    apparmor.fix_unprivileged_userns()


if __name__ == "__main__":
    main()
