"""Tests for ./agx_scripts/media/yt_dlp_playlist.py."""

import json
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.media import yt_dlp_playlist

URL: str = "https://example.com/playlist"
PLAYLIST: yt_dlp_playlist.Info = {
    "_type": "playlist",
    "id": "test-id",
    "title": "Test / ääkköset",
    "entries": [
        {"url": "https://example.com/1", "title": "First"},
        None,
        {"url": "https://example.com/2", "title": None},
    ],
}


class YtDlpPlaylistTestCase(unittest.TestCase):
    """Tests for saving the data of a playlist."""

    def setUp(self) -> None:
        """Mock the data extraction."""
        self.enterContext(mock.patch("builtins.print"))
        self.extract_info: mock.MagicMock = self.enterContext(
            mock.patch.object(yt_dlp_playlist.YoutubeDL, "extract_info", return_value=PLAYLIST))
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_save_playlist(self) -> None:
        """Check that the files are created in the directory even if the title has a slash, and overwritten."""
        for _ in range(2):
            yt_dlp_playlist.save_playlist(URL, self.directory)
            json_path, txt_path = sorted(self.directory.iterdir())
            assert json_path.stem == txt_path.stem
            assert txt_path.read_text() == "https://example.com/1 # First\nhttps://example.com/2 # NA\n"
            data = json.loads(json_path.read_text())
            assert data["title"] == PLAYLIST["title"]
            assert data["entries"] == PLAYLIST["entries"]
        self.extract_info.assert_called_with(URL, download=False)

    def test_errors(self) -> None:
        """Check that nothing is saved if there is no playlist."""
        for info in (None, {"_type": "video", "id": "video"}):
            self.extract_info.return_value = info
            with self.subTest(info=info), pytest.raises(SystemExit):
                yt_dlp_playlist.save_playlist(URL, self.directory)
        assert not list(self.directory.iterdir())
