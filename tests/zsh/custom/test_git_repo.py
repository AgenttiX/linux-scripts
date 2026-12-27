"""Tests for the Zsh functions that use the repositories in ~/Git or ~/git."""

import os
import pathlib
import shlex
import shutil
import subprocess
import tempfile
import unittest

from tests.helpers import GIT_ZSH, UTILS_ZSH


class ZshGitRepoTestCase(unittest.TestCase):
    """Tests for the Zsh functions that use the repositories in ~/Git or ~/git."""

    home: pathlib.Path

    def setUp(self) -> None:
        """Create a temporary home directory."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)

    def _run(self, command: str) -> subprocess.CompletedProcess[str]:
        # The external commands are replaced with functions that print their arguments.
        stubs = "; ".join(f'{name}() {{ print -r -- {name} "${{@}}" }}' for name in ("python3", "sudo", "uv"))
        sources = "; ".join(f"source {shlex.quote(str(path))}" for path in (UTILS_ZSH, GIT_ZSH))
        # The newline is needed, since aliases are expanded when a line is parsed.
        return subprocess.run(
            ["zsh", "-f", "-c", f"{sources}; {stubs}\n{command}"],
            capture_output=True,
            check=False,
            env={**os.environ, "HOME": str(self.home)},
            text=True,
        )

    def test_git_repo_dir(self) -> None:
        """Check that the repository is found in both directories, and that ~/Git is preferred."""
        (self.home / "git" / "repo").mkdir(parents=True)
        assert self._run("git-repo-dir repo").stdout == f"{self.home}/git/repo\n"
        # The repository is found in ~/git even if ~/Git exists.
        (self.home / "Git").mkdir()
        assert self._run("git-repo-dir repo").stdout == f"{self.home}/git/repo\n"
        (self.home / "Git" / "repo").mkdir()
        assert self._run("git-repo-dir repo").stdout == f"{self.home}/Git/repo\n"

    def test_commands(self) -> None:
        """Check that the commands use the repository in either directory and pass their arguments."""
        for parent in ("Git", "git"):
            base = self.home / parent
            for repo in ("agx-ai", "linux-scripts"):
                (base / repo).mkdir(parents=True)
            script = base / "linux-scripts" / "agx_scripts" / "security" / "clear_history.py"
            script.parent.mkdir(parents=True)
            script.write_text("#!/bin/sh\necho cleared\n")
            script.chmod(0o755)
            for command, expected in (
                ("agx-ai 'a b'", f"uv run --project {base}/agx-ai agx-ai a b\n"),
                ("clear-history", "cleared\n"),
                ("git-pull -j 1", f"python3 {base}/linux-scripts/agx_scripts/git/pull.py -j 1\n"),
                ("modem status", f"sudo {base}/linux-scripts/agx_scripts/drivers/modem.py status\n"),
                ("owui2pdf 'a b'", f"uv run --project {base}/agx-ai -m agx_ai.owui2pdf a b\n"),
            ):
                with self.subTest(parent=parent, command=command):
                    result = self._run(command)
                    assert result.returncode == 0, result.stderr
                    assert result.stdout == expected
            shutil.rmtree(base)

    def test_missing_repository(self) -> None:
        """Check that a missing repository is an error and that nothing is run."""
        for command in ("agx-ai", "clear-history", "git-pull", "git-repo-dir repo", "modem", "owui2pdf"):
            with self.subTest(command=command):
                result = self._run(command)
                assert result.returncode == 1
                assert not result.stdout
                assert "repository not found" in result.stderr
