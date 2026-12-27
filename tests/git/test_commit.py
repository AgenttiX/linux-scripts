"""Tests for ./agx_scripts/git/commit.py."""

import pathlib
import subprocess
import tempfile
import unittest

import pytest

from agx_scripts.git import commit


class CommitTestCase(unittest.TestCase):
    """Tests for getting information on commits."""

    def test_get_commit_hash(self) -> None:
        """The hash of the current commit is returned, and a repository without commits is an error."""
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = pathlib.Path(temp_dir)
            git = ["git", "-C", temp_dir, "-c", "user.name=Test", "-c", "user.email=test@example.com"]
            subprocess.run([*git, "init"], check=True, capture_output=True)
            with pytest.raises(subprocess.CalledProcessError):
                commit.get_commit_hash(repo)
            subprocess.run(
                [*git, "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "Test"],
                check=True, capture_output=True)
            log = subprocess.run([*git, "log", "--format=%H"], check=True, capture_output=True, text=True)
            assert commit.get_commit_hash(repo) == log.stdout.strip()
