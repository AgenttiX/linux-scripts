"""Tests for ./agx_scripts/maintenance/cleanup.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.maintenance import cleanup


class CleanupTestCase(unittest.TestCase):
    """Tests for the cleanup steps."""

    def test_remove_custom_files(self) -> None:
        """Check that only the listed regular files are removed."""
        with tempfile.TemporaryDirectory() as temp_dir:
            home = pathlib.Path(temp_dir)
            target = home / "target"
            target.write_text("keep")
            (home / cleanup.CUSTOM_HOME_FILES[0]).write_text("remove")
            (home / cleanup.CUSTOM_HOME_FILES[1]).symlink_to(target)
            (home / "other").write_text("keep")
            cleanup.remove_custom_files(home)
            remaining = sorted(path.name for path in home.iterdir())
            assert remaining == sorted([cleanup.CUSTOM_HOME_FILES[1], "other", "target"])
