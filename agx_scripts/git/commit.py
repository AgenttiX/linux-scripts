"""Utilities for Git commits."""

import pathlib
import subprocess


def get_commit_hash(repo: pathlib.Path) -> str:
    """Get the full hash of the current commit of a repository.

    :param repo: path to the repository
    :return: commit hash
    :raises CalledProcessError: if the path is not in a repository or the repository has no commits
    :raises OSError: if Git is not available
    """
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
