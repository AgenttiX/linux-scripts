"""Tests for ./agx_scripts/utils/archive.py."""

import pathlib
import unittest
from unittest import mock

from agx_scripts.utils import archive


class ArchiveTestCase(unittest.TestCase):
    """Tests for the archive utilities. No commands are run."""

    def test_create_archive(self) -> None:
        """The archive is created next to the directory, and its name contains the timestamp."""
        with mock.patch.object(archive, "run_interactive") as run_interactive:
            path = archive.create_archive(pathlib.Path("/tmp/report"), "2026-01-02_03-04-05")
        assert path == pathlib.Path("/tmp/report_2026-01-02_03-04-05.7z")
        run_interactive.assert_called_once_with(["7zr", "a", "-mx=9", str(path), "/tmp/report"])
