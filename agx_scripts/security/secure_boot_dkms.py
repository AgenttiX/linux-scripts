#!/usr/bin/env python3
"""Configure the Machine Owner Key (MOK) for the UEFI Secure Boot so that DKMS kernel modules work properly.

This script should be run as root.

https://wiki.ubuntu.com/UEFI/SecureBoot
https://wiki.debian.org/SecureBoot
https://wiki.archlinux.org/title/Unified_Extensible_Firmware_Interface/Secure_Boot
"""

import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install.utils import require_root
from agx_scripts.utils.files import edit_file
from agx_scripts.utils.misc import line_buffer_stdout
from agx_scripts.utils.run import run_interactive

DKMS_CONF: pathlib.Path = pathlib.Path("/etc/dkms/framework.conf")
MORTAR_COMMAND: str = "mortar-compilesigninstall"
#: Default lines of the DKMS config and their replacements
MORTAR_KEYS: dict[str, str] = {
    "# mok_signing_key=/var/lib/dkms/mok.key": 'mok_signing_key="/etc/mortar/private/db.key"',
    "# mok_certificate=/var/lib/dkms/mok.pub": 'mok_certificate="/etc/mortar/private/db.crt"',
}


def use_mortar_key(text: str) -> str:
    """Edit the DKMS config to use the Mortar MOK key.

    :param text: content of the config
    :return: new content of the config
    """
    return "".join(f"{MORTAR_KEYS.get(line, line)}\n" for line in text.splitlines())


def main() -> None:
    """Configure the MOK and update the initramfs and the bootloader."""
    require_root()
    line_buffer_stdout()
    has_mortar = shutil.which(MORTAR_COMMAND) is not None
    if has_mortar:
        print("Configuring DKMS to use the Mortar MOK key.")
        edit_file(DKMS_CONF, use_mortar_key)
    else:
        print("Currently enrolled MOK keys:")
        run_interactive(["mokutil", "--list-enrolled"], check=False)
        print("Configuring MOK for DKMS kernel modules.")
        run_interactive(["update-secureboot-policy", "--enroll-key"])
        print("New MOK keys:")
        run_interactive(["mokutil", "--list-new"], check=False)

    print("Updating initramfs.")
    run_interactive(["update-initramfs", "-u"])

    if has_mortar:
        print(f"Running {MORTAR_COMMAND} to update the EFI file.")
        run_interactive([MORTAR_COMMAND])
        print("DKMS MOK configuration ready. You should now reboot.")
    else:
        print("Updating GRUB configuration.")
        run_interactive(["update-grub"])
        print(
            "DKMS MOK configuration ready. "
            "You should now reboot and then input the MOK password to enroll the key.")


if __name__ == "__main__":
    main()
