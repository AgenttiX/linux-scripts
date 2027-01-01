"""Tests for ./agx_scripts/utils/root.py."""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

import pytest

from agx_scripts.utils import root


class RootTestCase(unittest.TestCase):
    """Tests for the root privilege utilities."""

    def setUp(self) -> None:
        """Mock the user and replacing the process."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=1000))
        self.execvp: mock.MagicMock = self.enterContext(mock.patch.object(os, "execvp"))

    def test_alert_if_not_root(self) -> None:
        """An error is raised only if not run as root."""
        with pytest.raises(PermissionError):
            root.alert_if_not_root()
        root.alert_if_not_root(fail=False)
        self.geteuid.return_value = 0
        root.alert_if_not_root()

    def test_alert_if_root(self) -> None:
        """An error is raised only if run as root."""
        root.alert_if_root(fail=True)
        self.geteuid.return_value = 0
        root.alert_if_root()
        with pytest.raises(RuntimeError):
            root.alert_if_root(fail=True)

    def test_require_root(self) -> None:
        """The script is stopped if it's run as the wrong user."""
        root.require_not_root()
        with pytest.raises(SystemExit):
            root.require_root()
        self.geteuid.return_value = 0
        root.require_root()
        with pytest.raises(SystemExit):
            root.require_not_root()

    def test_rerun_as_root(self) -> None:
        """The script is re-run with sudo only if not already root."""
        root.rerun_as_root("/test.py", ["--status"])
        self.execvp.assert_called_once_with("sudo", ["sudo", sys.executable, "/test.py", "--status"])
        self.execvp.reset_mock()
        self.geteuid.return_value = 0
        root.rerun_as_root("/test.py")
        self.execvp.assert_not_called()
