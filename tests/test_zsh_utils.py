"""Test zsh utilities."""

import os
import pathlib
import pwd
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

import pytest

from tests.utils import GIT_ZSH, PHYSICS_ZSH, UTILS_ZSH


class ZshCustomUtilsTestCase(unittest.TestCase):
    """Tests for the Zsh utility functions."""

    @staticmethod
    def _run_function(name: str, path: str | None = None) -> subprocess.CompletedProcess[str]:
        # The PATH is set after sourcing, so that the utilities can be sourced with the full PATH.
        command = f"source {UTILS_ZSH} && {'PATH=' + shlex.quote(path) + ' && ' if path else ''}{name}"
        return subprocess.run(
            ["zsh", "-c", command],
            capture_output=True,
            check=True,
            text=True,
        )

    @classmethod
    def _users(cls, command: str) -> set[str]:
        return {line.split()[0] for line in cls._run_function(command).stdout.splitlines()[1:]}

    @staticmethod
    def _usage_header() -> list[str]:
        gpu = ["%GPU", "VRAM"] if shutil.which("nvidia-smi") else []
        return ["USER", "%CPU", "%MEM", "MEM", *gpu, "PROCESSES"]

    def test_per_user_usage(self) -> None:
        """Check that the per-user resource usage has a header and the current user."""
        result = self._run_function("per-user-usage")
        lines = result.stdout.splitlines()
        assert len(lines) >= 1
        assert lines[0].split() == self._usage_header()
        # The current user should always have at least one running process.
        assert pathlib.Path.home().name in result.stdout
        # Root has processes, every process count is positive, and the memory is in GiB.
        assert "root" in [line.split()[0] for line in lines[1:]]
        assert all(int(line.split()[-1]) > 0 for line in lines[1:])
        assert all(re.fullmatch(r"\d+\.\dG", line.split()[3]) for line in lines[1:])

    def test_per_user_usage_without_nvidia_smi(self) -> None:
        """Check that the GPU columns are left out if nvidia-smi is not in PATH."""
        with tempfile.TemporaryDirectory() as tmp:
            for command in ("awk", "ps", "sort"):
                program = shutil.which(command)
                assert program is not None
                pathlib.Path(tmp, command).symlink_to(program)
            result = self._run_function("per-user-usage", path=tmp)
        lines = result.stdout.splitlines()
        assert lines[0].split() == ["USER", "%CPU", "%MEM", "MEM", "PROCESSES"]
        assert all(len(line.split()) == 5 for line in lines[1:])

    def test_active_users(self) -> None:
        """Check that the active users are the non-system users, root and gdm in alphabetical order."""
        result = self._run_function("active-users")
        lines = result.stdout.splitlines()
        assert lines[0].split() == self._usage_header()
        users = [line.split()[0] for line in lines[1:]]
        assert users == sorted(users)
        assert "root" in users
        if os.getuid() >= 1000:
            assert pathlib.Path.home().name in users
        # The other system users are left out.
        all_users = self._users("per-user-usage")
        system_users = all_users - set(users) - {"root", "gdm"}
        for user in system_users:
            assert pwd.getpwnam(user).pw_uid < 1000 or pwd.getpwnam(user).pw_uid == 65534

    def test_per_user_usage_keep(self) -> None:
        """Check that --keep replaces the system users that --non-system shows."""
        assert "root" not in self._users("per-user-usage --non-system --keep ''")
        assert "root" not in self._users("per-user-usage --non-system --keep=gdm")
        assert "root" in self._users("per-user-usage --non-system --keep=gdm,root")

    def test_per_user_usage_unknown_option(self) -> None:
        """Check that an unknown option is an error."""
        with pytest.raises(subprocess.CalledProcessError):
            self._run_function("per-user-usage --no-such-option")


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
        stubs = "; ".join(f'{name}() {{ print -r -- {name} "${{@}}" }}' for name in ("git", "python3", "sudo", "uv"))
        sources = "; ".join(f"source {shlex.quote(str(path))}" for path in (UTILS_ZSH, GIT_ZSH, PHYSICS_ZSH))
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
            for repo in ("agx-ai", "linux-scripts", "msc-thesis2", "pttools"):
                (base / repo).mkdir(parents=True)
            script = base / "linux-scripts" / "security" / "clear_history.sh"
            script.parent.mkdir()
            script.write_text("#!/bin/sh\necho cleared\n")
            script.chmod(0o755)
            for command, expected in (
                ("agx-ai 'a b'", f"uv run --project {base}/agx-ai agx-ai a b\n"),
                ("clear-history", "cleared\n"),
                ("git-pull -j 1", f"python3 {base}/linux-scripts/git/pull.py -j 1\n"),
                ("modem status", f"sudo {base}/linux-scripts/modem.py status\n"),
                ("owui2pdf 'a b'", f"uv run --project {base}/agx-ai -m agx_ai.owui2pdf a b\n"),
                (
                    "update-thesis",
                    "".join(
                        f"git -C {base}/{repo} {action}\n"
                        for repo in ("pttools", "msc-thesis2")
                        for action in ("pull", "push")
                    ),
                ),
            ):
                with self.subTest(parent=parent, command=command):
                    result = self._run(command)
                    assert result.returncode == 0, result.stderr
                    assert result.stdout == expected
            shutil.rmtree(base)

    def test_missing_repository(self) -> None:
        """Check that a missing repository is an error and that nothing is run."""
        for command in (
            "agx-ai", "clear-history", "git-pull", "git-repo-dir repo", "modem", "owui2pdf", "update-thesis",
        ):
            with self.subTest(command=command):
                result = self._run(command)
                assert result.returncode == 1
                assert not result.stdout
                assert "repository not found" in result.stderr
