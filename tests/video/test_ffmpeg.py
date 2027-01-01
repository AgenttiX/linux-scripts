"""Tests for ./agx_scripts/video/ffmpeg.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.video import ffmpeg


class FFmpegTestCase(unittest.TestCase):
    """Tests for processing videos. FFmpeg is not run."""

    def setUp(self) -> None:
        """Create a video file in a temporary directory."""
        self.old: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())) / "a b.c-old.mp4"
        self.video: pathlib.Path = self.old.with_name("a b.c.mp4")
        self.video.write_text("original")
        self.return_code: int = 0
        self.enterContext(mock.patch.object(ffmpeg, "tool_exists", return_value=True))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.run: mock.MagicMock = self.enterContext(
            mock.patch.object(ffmpeg, "run_interactive", side_effect=self.convert))

    def convert(self, command: list[str], check: bool) -> int:
        """Write an output file in place of FFmpeg.

        :param command: FFmpeg command
        :param check: whether an exception would be raised for errors
        :return: exit code
        """
        assert not check
        pathlib.Path(command[-1]).write_text("new")
        return self.return_code

    def test_fix_rotation(self) -> None:
        """The original video is kept, and not overwritten when running again."""
        assert ffmpeg.fix_rotation_main([str(self.video)]) == 0
        self.run.assert_called_once_with(
            ["ffmpeg", "-display_rotation", "0", "-i", str(self.old), "-c", "copy", str(self.video)], check=False)
        for _ in range(2):
            assert self.old.read_text() == "original"
            assert self.video.read_text() == "new"
            assert ffmpeg.fix_rotation_main([str(self.video)]) == 1
        self.run.assert_called_once()

    def test_fix_rotation_fails(self) -> None:
        """The original video is restored if FFmpeg fails, and the other videos are still processed."""
        self.return_code = 1
        assert ffmpeg.fix_rotation_main([str(self.video.with_name("missing.mp4")), str(self.video)]) == 1
        self.run.assert_called_once()
        assert self.video.read_text() == "original"
        assert not self.old.exists()

    def test_trim_video(self) -> None:
        """The streams are copied, and the exit code is returned."""
        self.return_code = 2
        output = str(self.video.with_name("new.mp4"))
        assert ffmpeg.trim_video_main([str(self.video), "1", "00:00:02", output]) == 2
        self.run.assert_called_once_with(
            ["ffmpeg", "-i", str(self.video), "-ss", "1", "-to", "00:00:02", "-c:v", "copy", "-c:a", "copy", output],
            check=False)
