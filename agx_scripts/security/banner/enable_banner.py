#!/usr/bin/env python3
"""Enable the login banner of the SSH server.

This script should be run as root.

https://help.ubuntu.com/community/StricterDefaults#SSH_Welcome_Banner
https://www.cryptsus.com/blog/how-to-secure-your-ssh-server-with-public-key-elliptic-curve-ed25519-crypto.html
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.ssh import configure_sshd
from agx_scripts.utils.files import install_file
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run

BANNER_SOURCE: pathlib.Path = pathlib.Path(__file__).resolve().parent / "issue.net"
BANNER_TARGET: pathlib.Path = pathlib.Path("/etc/issue.net")


def main() -> None:
    """Install the banner and configure the SSH server to use it."""
    require_root()
    install_file(BANNER_SOURCE, BANNER_TARGET)
    configure_sshd.set_option("Banner", str(BANNER_TARGET))
    run(["systemctl", "restart", "ssh.service"])
    run(["systemctl", "--no-pager", "status", "ssh.service"])


if __name__ == "__main__":
    main()
