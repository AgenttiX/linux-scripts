#!/usr/bin/env python3
"""Fix the fans ramping up and down on Supermicro server motherboards.

The motherboard sets the fans to the full speed if their speed drops below the lower thresholds,
which are by default too high for slowly rotating fans. This script lowers the thresholds of all fans.
This script should be run as root, and requires ipmitool.

https://www.truenas.com/community/threads/fans-ramping-up-and-down-and-fan-mode-option-not-visible-in-ipmi-supermicro-x9scm-f.70826/
https://www.truenas.com/community/resources/how-to-change-ipmi-sensor-thresholds-using-ipmitool.35/
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run

#: Lower non-recoverable, critical and non-critical thresholds (RPM).
#: My home server has Noctua NF-A12x25 PWM fans, which are rated for 450 - 2000 RPM,
#: and Arctic Freezer 4U SP3, which is rated for 400 - 2300 RPM.
#: https://www.amazon.de/-/en/gp/product/B07C5VG64V/
#: https://www.arctic.de/en/Freezer-4U-SP3/ACFRE00081A
#: The motherboard rounds the first two of these to 140.
LOWER_THRESHOLDS: tuple[int, int, int] = (100, 200, 450)


def parse_fans(sensors: list[str]) -> list[str]:
    """Get the names of the fans.

    :param sensors: output lines of ``ipmitool sensor list all``
    :return: fan names
    """
    return [line.split("|", 1)[0].strip() for line in sensors if line.startswith("FAN")]


def main() -> None:
    """Set the thresholds of all fans.

    :raises SystemExit: if not run as root, if ipmitool is not installed, or if there are no fans
    """
    require_root()
    if not command_exists("ipmitool"):
        raise SystemExit('The command "ipmitool" was not found. Please install it.')
    fans = parse_fans(run(["ipmitool", "sensor", "list", "all"], get_output=True, print_output=False)[1])
    if not fans:
        raise SystemExit("No fans were found.")
    for fan in fans:
        print(f"Configuring {fan}")
        run(["ipmitool", "sensor", "thresh", fan, "lower", *(str(value) for value in LOWER_THRESHOLDS)])


if __name__ == "__main__":
    main()
