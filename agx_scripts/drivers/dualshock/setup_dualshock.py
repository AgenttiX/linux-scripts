#!/usr/bin/env python3
"""Configure DualShock 3 and 4 controllers for use over USB and Bluetooth.

This script should be run as root.

Note: PS3 controllers (DualShock 3) may not work over Bluetooth without ``--allow-unbonded``.
It is not enabled by default, as it weakens the Bluetooth security of the whole computer.
It is not needed for USB.

https://wiki.rpcs3.net/index.php?title=Help:Controller_Configuration#On_Linux
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.drivers import udev
from agx_scripts.install import apt
from agx_scripts.install.utils import require_root
from agx_scripts.utils.files import write_file
from agx_scripts.utils.run import run

BLUETOOTH_INPUT_CONF: pathlib.Path = pathlib.Path("/etc/bluetooth/input.conf")
PS3_NOTE: str = (
    "Note: PS3 controllers may not work over Bluetooth without the insecure option --allow-unbonded. "
    "See --help for details. They can be used over USB without it."
)
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent
UNBONDED_WARNING: str = (
    "WARNING! Allowing unbonded Bluetooth input devices disables the protection against CVE-2023-45866. "
    "A nearby attacker may be able to connect as a keyboard without pairing and type commands. "
    f"To restore the protection, set ClassicBondedOnly=true in {BLUETOOTH_INPUT_CONF} "
    "and restart the Bluetooth service."
)


def enable_pairing_without_pin(path: pathlib.Path = BLUETOOTH_INPUT_CONF) -> None:
    """Enable pairing PS3 controllers without a PIN.

    This allows unbonded input devices, which disables the protection against CVE-2023-45866.

    https://www.reddit.com/r/linux_gaming/comments/18p5mqu/ps3_controller_pin/
    https://askubuntu.com/questions/1497783/why-does-official-ps3-bluetooth-controller-no-longer-work-and-pin-code-suddenly

    :param path: path to the input config of BlueZ
    """
    old = path.read_text()
    new = old.replace("#ClassicBondedOnly=true", "ClassicBondedOnly=false")
    if new != old:
        write_file(path, new, mode=path.stat().st_mode & 0o777)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command-line arguments.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :return: parsed arguments
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--allow-unbonded", action="store_true",
        help="Allow pairing PS3 controllers over Bluetooth without a PIN. "
             "INSECURE: a nearby attacker may be able to connect as a keyboard without pairing (CVE-2023-45866).")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Install the dependencies and configure the controllers.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    args = parse_args(argv)
    require_root()
    # You may also want to install bluez-tools, but in my experience it's not necessary.
    apt.install(["bluez"], update=True)

    udev.install_rules(sorted(SCRIPT_DIR.glob("*.rules")))

    if args.allow_unbonded:
        print(UNBONDED_WARNING)
        print("Enabling PS3 controller pairing without PIN.")
        enable_pairing_without_pin()
    else:
        print(PS3_NOTE)
    print("Restarting the Bluetooth service.")
    run(["systemctl", "restart", "bluetooth"])
    print("DualShock setup complete.")


if __name__ == "__main__":
    main()
