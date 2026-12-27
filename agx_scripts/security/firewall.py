#!/usr/bin/env python3
"""Configure and enable the firewall (UFW) for the software that is installed.

This script should be run as root.
"""

import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install.utils import require_root
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.run import run, run_interactive


def allow(rule: str, comment: str) -> None:
    """Allow incoming connections.

    :param rule: port or UFW application profile
    :param comment: comment for the rule
    """
    run(["ufw", "allow", rule, "comment", comment])


def main() -> None:
    """Configure and enable the firewall."""
    require_root()
    line_buffer_stdout()
    if shutil.which("mosh"):
        allow("mosh", "Mosh")
    allow("ssh", "SSH")
    if shutil.which("steam"):
        # SteamVR's vrlink driver receives the Steam Frame's VR stream on this port.
        allow("10400/udp", "SteamVR Link (Steam Frame)")
    if shutil.which("syncthing"):
        allow("22000/tcp", "Syncthing")
        allow("21027/udp", "Syncthing Discovery")
        print("Do you want to allow Syncthing remote GUI access?")
        if yes_or_no():
            allow("8384", "Syncthing GUI")
    # This may ask for a confirmation when connected over SSH.
    run_interactive(["ufw", "enable"])


if __name__ == "__main__":
    main()
