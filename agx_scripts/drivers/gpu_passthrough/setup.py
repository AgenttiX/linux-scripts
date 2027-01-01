#!/usr/bin/env python3
"""Install the udev rules for GPU passthrough.

This script should be run as root.
The PCIe addresses in ``40-passthrough.rules`` have to be changed to correspond to your devices,
along with those in ``utils.py``.
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.drivers import udev
from agx_scripts.utils.root import require_root

RULES_PATH: pathlib.Path = pathlib.Path(__file__).resolve().parent / "40-passthrough.rules"


def main() -> None:
    """Install the udev rules and print the status of all the rules."""
    require_root()
    udev.install_rules([RULES_PATH])
    udev.print_status()


if __name__ == "__main__":
    main()
