#!/usr/bin/env python3
"""Configure the monitors of my desktop computer for using either the computer or the TV."""

import argparse
from collections.abc import Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run_interactive, tool_exists

PRIMARY: str = "DP-1"
VG248: str = "DP-2"
VE247: str = "DP-3"
TV: str = "HDMI-A-1"

#: Settings of each monitor for kscreen-doctor
CONFIGS: dict[str, tuple[tuple[str, str], ...]] = {
    "pc": (
        (PRIMARY, "enable"), (VG248, "enable"), (VE247, "enable"), (TV, "disable"),
        (PRIMARY, "mode.3440x1440@144"), (VG248, "mode.1920x1080@144"), (VE247, "mode.1920x1080@60"),
        (VG248, "position.0,180"), (PRIMARY, "position.1920,0"), (VE247, "position.5360,180"),
        (PRIMARY, "hdr.enable"),
    ),
    "tv": (
        (PRIMARY, "disable"), (VG248, "disable"), (VE247, "enable"), (TV, "enable"),
        (VE247, "mode.1920x1080@60"), (TV, "mode.3840x2160@120"),
        (VE247, "position.0,0"), (TV, "position.0,0"),
        (TV, "wcg.enable"), (TV, "scale.2"),
    ),
}


def configure(config: str) -> int:
    """Apply a monitor configuration.

    :param config: name of the configuration
    :return: exit code
    """
    if not tool_exists("kscreen-doctor"):
        return 1
    return run_interactive(
        ["kscreen-doctor", *(f"output.{output}.{setting}" for output, setting in CONFIGS[config])], check=False)


def main(argv: Sequence[str] | None = None) -> int:
    """Configure the monitors.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(prog="monitorconf", description=__doc__)
    parser.add_argument("config", type=str.lower, choices=CONFIGS, help="configuration to apply")
    return configure(parser.parse_args(argv).config)


if __name__ == "__main__":
    sys.exit(main())
