"""Tests for ./agx_scripts/image/convert_all_to_separate_pdfs.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.image import convert_all_to_separate_pdfs as convert


class ConvertTestCase(unittest.TestCase):
    """Tests for converting images to PDF. ImageMagick is not run."""

    def setUp(self) -> None:
        """Create a temporary directory and mock the commands."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.command_exists: mock.MagicMock = self.enterContext(
            mock.patch.object(convert, "command_exists", return_value=True))
        self.run_command: mock.MagicMock = self.enterContext(mock.patch.object(convert, "run"))

    def test_convert(self) -> None:
        """Check that only the PNG images are converted, and that the results are in the same folder."""
        for name in ("b.png", "a.1.png", "c.jpg"):
            (self.directory / name).touch()
        convert.main([str(self.directory)])
        assert self.run_command.call_args_list == [
            mock.call(["magick", f"{self.directory}/{name}.png", f"{self.directory}/{name}.pdf"])
            for name in ("a.1", "b")
        ]

    def test_old_version(self) -> None:
        """Check that ImageMagick 6 is supported."""
        self.command_exists.side_effect = lambda name: name == "convert"
        (self.directory / "a.png").touch()
        convert.main([str(self.directory)])
        assert self.run_command.call_args.args[0][0] == "convert"

    def test_errors(self) -> None:
        """Check that a missing folder, images or ImageMagick is an error."""
        with contextlib.redirect_stderr(io.StringIO()), pytest.raises(SystemExit):
            convert.main([str(self.directory / "missing")])
        with pytest.raises(SystemExit, match="No PNG images"):
            convert.main([str(self.directory)])
        self.command_exists.return_value = False
        with pytest.raises(SystemExit, match="ImageMagick"):
            convert.main([str(self.directory)])
