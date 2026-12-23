"""Tests for the fun sudo commands of zsh."""

import os
import re
import shlex
import shutil
import subprocess
import unittest

from tests.helpers import SUDO_ZSH


@unittest.skipIf(shutil.which("zsh") is None, "Zsh is not installed")
class ZshSudoTestCase(unittest.TestCase):
    """Tests for the fun sudo commands."""

    NAMES = ("fuck", "fucking", "please")
    # Sudo is replaced with a function, so that the tests never run anything as root.
    STUB = "sudo() { print -r -- SUDO \"${(j:|:)@}\" }"

    @classmethod
    def _run(cls, command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["zsh", "-f", "-c", f"source {shlex.quote(str(SUDO_ZSH))}; {cls.STUB}\n{command}"],
            capture_output=True,
            check=False,
            text=True,
        )

    @classmethod
    def _run_interactive(cls, *lines: str) -> list[str]:
        """Type the lines to an interactive shell.

        :param lines: the lines to type
        :return: the arguments of each sudo call
        """
        setup = (
            "setopt hist_ignore_space",
            "alias greet='echo hello'",
            f"source {shlex.quote(str(SUDO_ZSH))}",
            cls.STUB,
        )
        result = subprocess.run(
            ["zsh", "-f", "-i"],
            capture_output=True,
            check=False,
            env={**os.environ, "HISTFILE": ""},
            input="\n".join((*setup, *lines, "exit", "")),
            # The shell must not take over the terminal in which the tests are run.
            start_new_session=True,
            text=True,
            timeout=30,
        )
        return re.findall(r"SUDO (.*)", result.stdout)

    def test_arguments(self) -> None:
        """Check that the arguments are run with sudo as such."""
        for name in self.NAMES:
            with self.subTest(name=name):
                assert self._run(f"{name} echo 'a b' '$c'").stdout == "SUDO echo|a b|$c\n"

    def test_no_previous_command(self) -> None:
        """Check that nothing is run if there is no previous command."""
        for name in self.NAMES:
            with self.subTest(name=name):
                result = self._run(name)
                assert result.returncode == 1
                assert not result.stdout
                assert f"{name}: no previous command" in result.stderr

    def test_previous_command(self) -> None:
        """Check that the previous command is run with sudo if there are no arguments."""
        for name in self.NAMES:
            for previous, expected in (
                ("echo 'a  b' \"c $((1 + 1))\" d\\ e", "echo|a  b|c 2|d e"),
                # The history would not have this command.
                (" echo space", "echo|space"),
                ("greet you", "echo|hello|you"),
                ("echo a | cat", "echo|a"),
                # The earlier use of these commands was already with sudo.
                (f"{name} echo a", "echo|a"),
            ):
                with self.subTest(name=name, previous=previous):
                    assert self._run_interactive("echo older", previous, name)[-1] == expected

    def test_repeated(self) -> None:
        """Check that the commands can be repeated without running themselves with sudo."""
        assert self._run_interactive("echo a", "fuck", "please", "please | cat", "fucking") == ["echo|a"] * 4

    def test_same_line(self) -> None:
        """Check that a command line that ends with one of these commands is run with sudo only once."""
        for line in ("echo b; please", "echo b && please"):
            with self.subTest(line=line):
                assert self._run_interactive("echo a", line) == ["echo|b"]

    def test_redirection(self) -> None:
        """Check that a redirection is not mistaken for an argument."""
        assert self._run_interactive("echo a", "please 2>&1", "please") == ["echo|a"] * 2
