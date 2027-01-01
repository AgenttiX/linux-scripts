#!/usr/bin/env python3
"""Configure the host for passing a GPU through to a virtual machine.

Commands:
  setup  install the udev rules that remove the PCIe devices from the host
  start  prepare the host before starting the virtual machine
  stop   return the resources to the host after the virtual machine has been stopped

The script re-runs itself with sudo if it's not run as root.
"""

import argparse
from collections.abc import Callable, Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.drivers.gpu_passthrough import setup, start, stop
from agx_scripts.utils.misc import line_buffer_stdout
from agx_scripts.utils.root import rerun_as_root

COMMANDS: dict[str, Callable[[], None]] = {
    "setup": setup.main,
    "start": start.main,
    "stop": stop.main,
}


def main(argv: Sequence[str] | None = None) -> None:
    """Run the given command.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=COMMANDS)
    args = parser.parse_args(argv)
    rerun_as_root(__file__, [args.command])
    line_buffer_stdout()
    COMMANDS[args.command]()


if __name__ == "__main__":
    main()
