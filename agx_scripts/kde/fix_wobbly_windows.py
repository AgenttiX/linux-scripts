#!/usr/bin/env python3
"""Disable the Wobbly Windows effect of KWin persistently.

Kubuntu ships ``/usr/share/kubuntu-default-settings/kf5-settings/kwinrc`` with
``wobblywindowsEnabled=true``, and that directory is part of ``XDG_CONFIG_DIRS``.

When the Wobbly Windows effect is unticked in
System Settings -> Window Management -> Desktop Effects,
the KCM assumes the effect's built-in default is "disabled" and, instead of
writing ``false``, it writes the KConfig revert-to-default marker::

    [Plugins]
    wobblywindowsEnabled[$d]

KConfig then resolves that entry through the cascade, where it picks up the
Kubuntu default of ``true``, so the effect comes back on the next KWin start.

The fix is to write an explicit ``false`` into ``~/.config/kwinrc``, which overrides
the distribution default instead of deferring to it.
"""

import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run, run_cmd


def disable_wobbly_windows(kwinrc: str = "kwinrc") -> None:
    """Disable the effect in the KWin config.

    :param kwinrc: absolute path to the config, or its name in ``~/.config``
    :raises SystemExit: if kwriteconfig is not available
    """
    kwriteconfig = shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5")
    if kwriteconfig is None:
        raise SystemExit("Neither kwriteconfig6 nor kwriteconfig5 was found.")
    print(f"Disabling the Wobbly Windows effect in {kwinrc}")
    run([kwriteconfig, "--file", kwinrc, "--group", "Plugins", "--key", "wobblywindowsEnabled", "false"])


def main() -> None:
    """Disable the effect and apply the change to the running session, if there is one."""
    disable_wobbly_windows()
    if run_cmd(["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"]) is not None:
        print("Reloaded the KWin configuration")


if __name__ == "__main__":
    main()
