"""Tests for ./utils/misc_utils.py."""

import contextlib
import functools
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import pytest

from utils import misc_utils as utils


class UtilsTestCase(unittest.TestCase):
    """Smoke tests for the miscellaneous utilities."""

    @staticmethod
    def test_print_info() -> None:
        """Check that printing info does not fail."""
        utils.print_info("test")

    @staticmethod
    def test_run() -> None:
        """Check that running a command does not fail."""
        utils.run(["echo", "test"])

    def test_run_check(self) -> None:
        """Check that a failing command raises an error only when checked."""
        with pytest.raises(subprocess.CalledProcessError):
            utils.run(["false"])
        assert utils.run(["false"], check=False) == 1

    def test_run_interactive(self) -> None:
        """Check that running a command interactively returns its return code."""
        assert utils.run_interactive(["true"]) == 0
        assert utils.run_interactive(["false"], check=False) == 1

    def test_run_large_output(self) -> None:
        """Check that a command with more output than fits in a pipe buffer does not deadlock."""
        script = "import sys\nfor i in range(20000): print('x' * 20)\nprint('err', file=sys.stderr)"
        ret, output = utils.run(
            [sys.executable, "-c", script], get_output=True, print_output=False)
        assert ret == 0
        assert len(output) == 20001
        assert "err" in output

    def test_run_output(self) -> None:
        """Check that the output of a command is captured."""
        ret, output = utils.run(["echo", "test"], get_output=True, print_output=False)
        assert ret == 0
        assert output == ["test"]

    def test_apply_backspaces(self) -> None:
        """Check that erased progress indicators are removed."""
        assert utils.apply_backspaces("File ... 10%\b\b\b   \b\b\b50%\b\b\b   \b\b\bOK!") == "File ... OK!"
        assert utils.apply_backspaces("\b\btest") == "test"

    def test_run_live(self) -> None:
        """Check that partial lines are shown immediately, and only complete lines are logged."""
        # The second command waits until the first part of the line has been shown.
        script = (
            "import sys; print('Progress 10%', end='', flush=True); assert sys.stdin.readline() == 'shown\\n'; "
            "print('\\b\\b\\bOK', flush=True); print('end', end=''); sys.exit(3)")
        read_fd, write_fd = os.pipe()
        shown: list[bytes] = []

        class Stdout(io.BytesIO):
            """Output that allows the command to continue once something has been shown."""

            def flush(self) -> None:
                if self.getvalue() and not shown:
                    shown.append(self.getvalue())
                    os.write(write_fd, b"shown\n")

        stdout = Stdout()
        with os.fdopen(read_fd) as stdin, os.fdopen(write_fd, "w"), \
                mock.patch.object(utils.sp, "Popen", functools.partial(subprocess.Popen, stdin=stdin)), \
                contextlib.redirect_stdout(io.TextIOWrapper(stdout)), \
                self.assertLogs(utils.logger, "INFO") as logs:
            assert utils.run_live([sys.executable, "-c", script]) == 3
        assert shown == [b"Progress 10%"]
        assert [record.getMessage() for record in logs.records][1:] == [
            "Progress OK", "end", "Return code: 3"]

    def test_run_tee(self) -> None:
        """Check that stdout and stderr are both shown and saved in order, and the return code is returned."""
        script = "import sys; print(1, flush=True); print(2, file=sys.stderr); print(3, end=''); sys.exit(4)"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "out.txt"
            stdout = io.TextIOWrapper(io.BytesIO())
            with contextlib.redirect_stdout(stdout):
                assert utils.run_tee([sys.executable, "-c", script], path, cwd=temp_dir) == 4
            assert path.read_bytes() == b"1\n2\n3"
            assert stdout.buffer.getvalue() == b"1\n2\n3"
