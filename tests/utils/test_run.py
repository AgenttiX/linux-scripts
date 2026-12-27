"""Tests for ./agx_scripts/utils/run.py."""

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

from agx_scripts.utils import run


class RunTestCase(unittest.TestCase):
    """Tests for running external commands."""

    @staticmethod
    def test_run() -> None:
        """Check that running a command does not fail."""
        run.run(["echo", "test"])

    def test_run_check(self) -> None:
        """Check that a failing command raises an error only when checked."""
        with pytest.raises(subprocess.CalledProcessError):
            run.run(["false"])
        assert run.run(["false"], check=False) == 1

    def test_run_interactive(self) -> None:
        """Check that running a command interactively returns its return code."""
        assert run.run_interactive(["true"]) == 0
        assert run.run_interactive(["false"], check=False) == 1

    def test_run_large_output(self) -> None:
        """Check that a command with more output than fits in a pipe buffer does not deadlock."""
        script = "import sys\nfor i in range(20000): print('x' * 20)\nprint('err', file=sys.stderr)"
        ret, output = run.run(
            [sys.executable, "-c", script], get_output=True, print_output=False)
        assert ret == 0
        assert len(output) == 20001
        assert "err" in output

    def test_run_output(self) -> None:
        """Check that the output of a command is captured."""
        ret, output = run.run(["echo", "test"], get_output=True, print_output=False)
        assert ret == 0
        assert output == ["test"]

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
                mock.patch.object(run.sp, "Popen", functools.partial(subprocess.Popen, stdin=stdin)), \
                contextlib.redirect_stdout(io.TextIOWrapper(stdout)), \
                self.assertLogs(run.logger, "INFO") as logs:
            assert run.run_live([sys.executable, "-c", script]) == 3
        assert shown == [b"Progress 10%"]
        assert [record.getMessage() for record in logs.records][1:] == [
            "Progress OK", "end", "Return code: 3"]

    def test_run_live_check(self) -> None:
        """Check that a failure is an error if requested."""
        with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), pytest.raises(subprocess.CalledProcessError):
            run.run_live([sys.executable, "-c", "raise SystemExit(3)"], check=True)

    def test_run_tee(self) -> None:
        """Check that stdout and stderr are both shown and saved in order, and the return code is returned."""
        script = "import sys; print(1, flush=True); print(2, file=sys.stderr); print(3, end=''); sys.exit(4)"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "out.txt"
            stdout = io.TextIOWrapper(io.BytesIO())
            with contextlib.redirect_stdout(stdout):
                assert run.run_tee([sys.executable, "-c", script], path, cwd=temp_dir) == 4
            assert path.read_bytes() == b"1\n2\n3"
            assert stdout.buffer.getvalue() == b"1\n2\n3"

    def test_run_to_file(self) -> None:
        """Only stdout is saved when stderr is excluded, and missing commands do not raise an error."""
        command = ["sh", "-c", "echo out; echo err >&2; exit 3"]
        for stderr, expected in ((True, b"out\nerr\n"), (False, b"out\n")):
            with self.subTest(stderr=stderr), tempfile.TemporaryFile() as file:
                assert run.run_to_file(command, file, stderr=stderr) == 3
                file.seek(0)
                assert file.read() == expected
        with tempfile.TemporaryFile() as file:
            assert run.run_to_file(["nonexistent-tool"], file) == 127
