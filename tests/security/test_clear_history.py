"""Tests for ./agx_scripts/security/clear_history.py."""

import unittest
from unittest import mock

from agx_scripts.security import clear_history


class ClearHistoryTestCase(unittest.TestCase):
    """Tests for clearing the history. No commands are run."""

    def test_main(self) -> None:
        """Only BleachBit is run from the maintenance steps, and the caches are dropped after syncing."""
        calls = mock.Mock()
        with (
            mock.patch.object(clear_history.maintenance, "main", calls.maintenance),
            mock.patch.object(clear_history.os, "sync", calls.sync),
            mock.patch.object(clear_history, "run_interactive", calls.run_interactive),
            mock.patch.object(clear_history.disks, "trim", calls.trim),
        ):
            clear_history.main()
        assert calls.mock_calls == [
            mock.call.maintenance(["--bleachbit-only"]),
            mock.call.sync(),
            mock.call.run_interactive(["sysctl", "vm.drop_caches=3"], sudo=True),
            mock.call.trim(),
        ]
