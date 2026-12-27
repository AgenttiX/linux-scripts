"""Tests for ./agx_scripts/security/unattended_upgrades/configure_updates.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.security.unattended_upgrades import configure_updates


class ConfigureUpdatesTestCase(unittest.TestCase):
    """Tests for configuring unattended upgrades."""

    def test_backup_config(self) -> None:
        """The original config is backed up only once."""
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch("builtins.print"):
            config = pathlib.Path(temp_dir) / "config"
            backup = pathlib.Path(temp_dir) / "config.bak"
            configure_updates.backup_config(config, backup)
            assert not backup.exists()
            for content in ("original", "new"):
                config.write_text(content)
                configure_updates.backup_config(config, backup)
                assert backup.read_text() == "original"

    def test_sources(self) -> None:
        """The files to install exist."""
        assert configure_updates.CONFIG_SOURCE.is_file()
        assert configure_updates.SCRIPT_SOURCE.is_file()
