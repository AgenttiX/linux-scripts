"""Tests for ./agx_scripts/kde/monitors.py."""

import unittest
from unittest import mock

from agx_scripts.kde import monitors


class MonitorsTestCase(unittest.TestCase):
    """Tests for configuring the monitors. No commands are run."""

    def test_main(self) -> None:
        """All settings are applied with a single command, and its exit code is returned."""
        with (
            mock.patch.object(monitors, "tool_exists", return_value=True),
            mock.patch.object(monitors, "run_interactive", return_value=3) as run,
        ):
            assert monitors.main(["TV"]) == 3
        run.assert_called_once_with([
            "kscreen-doctor",
            "output.DP-1.disable", "output.DP-2.disable", "output.DP-3.enable", "output.HDMI-A-1.enable",
            "output.DP-3.mode.1920x1080@60", "output.HDMI-A-1.mode.3840x2160@120",
            "output.DP-3.position.0,0", "output.HDMI-A-1.position.0,0",
            "output.HDMI-A-1.wcg.enable", "output.HDMI-A-1.scale.2",
        ], check=False)
