#!/usr/bin/env python3
"""Configure the Steam Frame wireless adapter: set the Wi-Fi regulatory domain and disable power saving.

Usage: ``./agx_scripts/frame/__main__.py [--country FI]``, or ``python3 -m agx_scripts.frame [--country FI]``
in the repository directory.
See ``set_regdomain.py`` and ``disable_powersave.py`` for details.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.frame import disable_powersave, set_regdomain
from agx_scripts.utils.misc import print_info
from agx_scripts.utils.root import rerun_as_root


def main(argv: Sequence[str] | None = None) -> None:
    """Run all the Steam Frame scripts.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--country",
        help="ISO 3166-1 alpha-2 country code, e.g. FI. Detected from the other Wi-Fi adapters by default.",
    )
    args = parser.parse_args(argv)

    # Elevate once here, as the scripts would otherwise replace this process when re-running themselves with sudo.
    country_args = ["--country", args.country] if args.country else []
    rerun_as_root(__file__, country_args)

    steps: list[tuple[str, Callable[[], None]]] = [
        ("Setting the Wi-Fi regulatory domain", lambda: set_regdomain.main(country_args)),
        ("Disabling Wi-Fi power saving", lambda: disable_powersave.main([])),
    ]
    failed = False
    for title, step in steps:
        print_info(f"\n=== {title} ===")
        # Continue with the other steps even if one of them fails.
        try:
            step()
        except SystemExit as e:
            if e.code not in (None, 0):
                failed = True
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
