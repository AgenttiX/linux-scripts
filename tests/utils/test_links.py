"""Tests for ./agx_scripts/utils/links.py."""

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

import pytest

from agx_scripts.utils import links


class LinksTestCase(unittest.TestCase):
    """Tests for linking a directory."""

    link: pathlib.Path
    target: pathlib.Path
    tmp: pathlib.Path

    def setUp(self) -> None:
        """Create a target directory in a temporary directory."""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.tmp = pathlib.Path(temp_dir.name)
        self.target = self.tmp / "target"
        self.target.mkdir()
        (self.target / "config").write_text("new\n")
        self.link = self.tmp / "home" / ".config" / "git"

    def create(self) -> pathlib.Path | None:
        """Create the link without printing.

        :return: path of the backup, if one was created
        """
        with contextlib.redirect_stdout(io.StringIO()):
            return links.link_path(self.link, self.target)

    def check(self) -> None:
        """Check that the link points to the target."""
        assert links.is_link(self.link)
        assert self.link.resolve() == self.target.resolve()

    def test_link_path(self) -> None:
        """Check that the path is linked and that relinking is a no-op."""
        for _ in range(2):
            assert self.create() is None
            self.check()
        assert (self.link / "config").is_file()

    def test_backs_up_existing_dir(self) -> None:
        """Check that an existing directory is moved to a backup with its contents."""
        self.link.mkdir(parents=True)
        (self.link / "ignore").write_text("*.swp\n")
        backup = self.create()
        assert backup is not None
        assert (backup / "ignore").read_text() == "*.swp\n"
        self.check()

    def test_missing_target(self) -> None:
        """Check that an existing directory is kept if the target does not exist."""
        self.link.mkdir(parents=True)
        self.target = self.tmp / "missing"
        with pytest.raises(FileNotFoundError):
            self.create()
        assert self.link.is_dir()
        assert not links.is_link(self.link)

    def test_replaces_other_link(self) -> None:
        """Check that a link elsewhere is replaced without touching its old target, which may be missing."""
        other = self.tmp / "other"
        other.mkdir()
        (other / "config").write_text("old\n")
        self.link.parent.mkdir(parents=True)
        for old_target in (other, self.tmp / "moved"):
            with self.subTest(old_target=old_target):
                if links.is_link(self.link):
                    links.remove_link(self.link)
                links.create_link(self.link, old_target)
                assert self.create() is None
                self.check()
        assert (other / "config").read_text() == "old\n"

    @unittest.skipUnless(sys.platform == "win32", "Directory junctions exist only on Windows.")
    def test_junction_on_windows(self) -> None:
        """Check that a directory junction is used on Windows."""
        self.create()
        assert self.link.is_junction()
        assert not self.link.is_symlink()


if __name__ == "__main__":
    unittest.main()
