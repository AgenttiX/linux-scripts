#!/usr/bin/env python3
"""Attempt to fix issues with Samba by updating the group policies, and show the current configs.

This script should be run as root.
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.samba.utils import print_acl_support, update_group_policies
from agx_scripts.utils.misc import line_buffer_stdout
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run_interactive, tool_exists

CERT_DIR: pathlib.Path = pathlib.Path("/var/lib/samba/certs")


def show(title: str, command: list[str]) -> None:
    """Show the output of a command. Errors are ignored, so that the rest of the information is also shown.

    :param title: description of the output
    :param command: command and its arguments
    """
    print(f"{title}:")
    if tool_exists(command[0]):
        run_interactive(command, check=False)


def main() -> None:
    """Update the group policies and show the configs."""
    require_root()
    line_buffer_stdout()
    print_acl_support()
    show("Samba configuration", ["testparm", "--suppress-prompt"])
    if tool_exists("samba-gpupdate"):
        update_group_policies()
    show("CAs", ["getcert", "list-cas"])
    print("Certificates:")
    print("\n".join(sorted(path.name for path in CERT_DIR.glob("*"))) or "None")
    show("Winbindd ping", ["wbinfo", "--ping-dc"])
    show("Kerberos tickets", ["klist"])


if __name__ == "__main__":
    main()
