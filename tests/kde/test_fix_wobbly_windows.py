"""Tests for ./agx_scripts/kde/fix_wobbly_windows.py."""

import configparser
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.kde import fix_wobbly_windows


class FixWobblyWindowsMissingToolTestCase(unittest.TestCase):
    """Tests for systems without KDE."""

    def test_missing_kwriteconfig(self) -> None:
        """Check that a missing kwriteconfig is an error."""
        with mock.patch.object(shutil, "which", return_value=None), pytest.raises(SystemExit):
            fix_wobbly_windows.disable_wobbly_windows()


@unittest.skipIf(
    shutil.which("kwriteconfig6") is None and shutil.which("kwriteconfig5") is None,
    "kwriteconfig is not installed",
)
class FixWobblyWindowsTestCase(unittest.TestCase):
    """Tests for disabling the wobbly windows effect."""

    def setUp(self) -> None:
        """Create a temporary directory for the config."""
        self.enterContext(mock.patch("builtins.print"))
        self.kwinrc: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())) / "kwinrc"

    def _read(self) -> configparser.SectionProxy:
        parser = configparser.ConfigParser()
        parser.read(self.kwinrc)
        return parser["Plugins"]

    def _run(self) -> None:
        fix_wobbly_windows.disable_wobbly_windows(str(self.kwinrc))

    def test_writes_explicit_false(self) -> None:
        """Check that the effect is explicitly disabled in a new kwinrc."""
        self._run()
        assert self._read()["wobblywindowsenabled"] == "false"

    def test_replaces_revert_to_default_marker(self) -> None:
        """The KCM writes a revert-to-default marker, which the distro default then overrides."""
        self.kwinrc.write_text("[Plugins]\nwobblywindowsEnabled[$d]\n")
        self._run()
        assert "[$d]" not in self.kwinrc.read_text()
        assert self._read()["wobblywindowsenabled"] == "false"

    def test_is_idempotent(self) -> None:
        """Check that running the script twice gives the same kwinrc."""
        self._run()
        first = self.kwinrc.read_text()
        self._run()
        assert self.kwinrc.read_text() == first

    def test_preserves_other_settings(self) -> None:
        """Check that other plugin settings are kept."""
        self.kwinrc.write_text("[Plugins]\nblurEnabled=true\n")
        self._run()
        plugins = self._read()
        assert plugins["blurenabled"] == "true"
        assert plugins["wobblywindowsenabled"] == "false"
