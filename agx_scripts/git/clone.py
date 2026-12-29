#!/usr/bin/env python3

"""Clone a Git repository, unless it has already been cloned.

Usage: ``./agx_scripts/git/clone.py <url> <path>``
"""

import argparse
from collections.abc import Sequence
import pathlib
import subprocess
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.git import pull


def clone(url: str, path: pathlib.Path) -> None:
    """Clone a repository. The output of Git is shown on the terminal.

    :param url: URL or path of the repository to clone
    :param path: directory to clone the repository to, which must be empty or not exist
    :raises CalledProcessError: if the cloning fails
    :raises OSError: if Git is not available
    """
    # The "--" prevents Git from interpreting the URL as an option.
    subprocess.run(["git", "clone", "--", url, str(path)], check=True)


def clone_if_missing(url: str, path: pathlib.Path) -> bool:
    """Clone a repository, unless the path already has one. An existing repository is not updated.

    :param url: URL or path of the repository to clone
    :param path: directory of the repository
    :return: whether the repository was cloned
    :raises CalledProcessError: if the cloning fails, e.g. if the path has other files
    :raises OSError: if Git is not available
    """
    # Worktrees and submodules have a .git file instead of a directory.
    if (path / ".git").exists():
        return False
    clone(url, path)
    return True


def clone_or_pull(url: str, path: pathlib.Path) -> bool:
    """Clone a repository, or pull it if it has already been cloned.

    As in ``pull.py``, only fast-forward pulls are performed.
    A failed pull, e.g. without a network connection, is not an error, as the existing clone may still be usable.

    :param url: URL or path of the repository to clone. An existing repository is pulled from its own remote.
    :param path: directory of the repository
    :return: whether the repository is up to date, i.e. False if the pull failed
    :raises CalledProcessError: if the cloning fails, e.g. if the path has other files
    :raises OSError: if Git is not available for the cloning
    """
    if clone_if_missing(url, path):
        return True
    result = pull.pull(path)
    pull.print_result(result, color=False)
    return result.returncode == 0


def main(argv: Sequence[str] | None = None) -> int:
    """Clone the given repository, unless it has already been cloned.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url", help="URL or path of the repository to clone")
    parser.add_argument("path", type=pathlib.Path, help="directory to clone the repository to")
    args = parser.parse_args(argv)

    try:
        if not clone_if_missing(args.url, args.path):
            print(f"Already cloned: {args.path}")
    except subprocess.CalledProcessError as e:
        # Git has already printed the reason.
        return e.returncode
    except OSError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
