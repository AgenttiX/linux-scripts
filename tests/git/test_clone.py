"""Tests for ./agx_scripts/git/clone.py.

The tests use local repositories, so that no network connection is needed.
"""

import contextlib
import io
import pathlib
import subprocess
import tempfile
import unittest

import pytest

from agx_scripts.git import clone
from agx_scripts.git.commit import get_commit_hash


class CloneTestCase(unittest.TestCase):
    """Tests for cloning a repository."""

    def setUp(self) -> None:
        """Create an upstream repository."""
        self.tmp: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.upstream: pathlib.Path = self.tmp / "upstream"
        self.path: pathlib.Path = self.tmp / "clone"
        subprocess.run(["git", "init", str(self.upstream)], check=True, capture_output=True)

    def test_clone_if_missing(self) -> None:
        """The repository is cloned only once, and an existing clone is left as is."""
        assert clone.clone_if_missing(str(self.upstream), self.path)
        assert (self.path / ".git").is_dir()
        file = self.path / "file.txt"
        file.touch()
        assert not clone.clone_if_missing(str(self.upstream), self.path)
        assert file.exists()

    def test_clone_non_empty(self) -> None:
        """A directory with other files is an error, and the files are kept."""
        self.path.mkdir()
        file = self.path / "file.txt"
        file.touch()
        with pytest.raises(subprocess.CalledProcessError):
            clone.clone_if_missing(str(self.upstream), self.path)
        assert file.exists()

    def test_clone_option(self) -> None:
        """A URL that looks like an option is not interpreted as one."""
        with pytest.raises(subprocess.CalledProcessError):
            clone.clone("--bare", self.upstream)

    def test_clone_or_pull(self) -> None:
        """The repository is cloned first and then pulled, and a failed pull keeps the clone."""
        git = ["git", "-C", str(self.upstream), "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        commit = [*git, "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m"]
        subprocess.run([*commit, "First"], check=True, capture_output=True)
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            assert clone.clone_or_pull(str(self.upstream), self.path)
            assert not stdout.getvalue()
            subprocess.run([*commit, "Second"], check=True, capture_output=True)
            assert clone.clone_or_pull(str(self.upstream), self.path)
            assert get_commit_hash(self.path) == get_commit_hash(self.upstream)
            self.upstream.rename(self.tmp / "moved")
            assert not clone.clone_or_pull(str(self.upstream), self.path)
            assert "failed" in stdout.getvalue()
        assert (self.path / ".git").is_dir()

    def test_main(self) -> None:
        """The exit code tells whether the repository is available."""
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            assert clone.main([str(self.upstream), str(self.path)]) == 0
            assert not stdout.getvalue()
            assert clone.main([str(self.upstream), str(self.path)]) == 0
            assert "Already cloned" in stdout.getvalue()
        assert clone.main([str(self.tmp / "missing"), str(self.tmp / "other")]) != 0
