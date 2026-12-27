"""Tests for ./agx_scripts/testing/perftest.py."""

import contextlib
import io
import pathlib
import unittest
from unittest import mock
import urllib.error

import pytest

from agx_scripts.testing import perftest

DIRECTORY: pathlib.Path = pathlib.Path("/nonexistent/report")


class PerftestTestCase(unittest.TestCase):
    """Tests for the performance testing script. No commands are run."""

    def setUp(self) -> None:
        """Mock everything that would run commands or change the system."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(mock.patch.object(perftest, "alert_if_root"))
        self.steps: mock.Mock = mock.Mock()
        self.steps.run_interactive.return_value = 0
        self.steps.run_tee.return_value = 0
        self.enterContext(mock.patch.multiple(
            perftest, download_file=self.steps.download_file,
            run_interactive=self.steps.run_interactive, run_tee=self.steps.run_tee))
        self.enterContext(mock.patch.object(perftest.report, "main", self.steps.report))
        self.enterContext(mock.patch.object(perftest.apt, "install", self.steps.install))
        self.tool_exists: mock.MagicMock = self.enterContext(
            mock.patch.object(perftest, "tool_exists", return_value=True))
        self.which: mock.MagicMock = self.enterContext(
            mock.patch.object(perftest.shutil, "which", return_value="/usr/bin/tool"))

    def test_benchmark_outputs(self) -> None:
        """The benchmarks do not overwrite each other's results."""
        outputs = [benchmark.output for benchmark in perftest.get_benchmarks(DIRECTORY)]
        assert len(set(outputs)) == len(outputs)

    def test_install_pts(self) -> None:
        """The Phoronix Test Suite is downloaded and configured only if it's not installed."""
        perftest.install_pts()
        self.steps.download_file.assert_not_called()
        self.which.return_value = None
        perftest.install_pts()
        self.steps.download_file.assert_called_once_with(perftest.PTS_URL, perftest.PTS_DEB)
        self.steps.install.assert_called_once_with([str(perftest.PTS_DEB)])
        self.steps.run_interactive.assert_any_call(["phoronix-test-suite", "batch-setup"], check=False)

    def test_install_pts_offline(self) -> None:
        """A failed download does not prevent running the other benchmarks."""
        self.which.return_value = None
        self.steps.download_file.side_effect = urllib.error.URLError("offline")
        perftest.install_pts()
        self.steps.install.assert_not_called()

    def test_main(self) -> None:
        """The report is created first, as it cleans the output directory, and then all the benchmarks are run."""
        perftest.main([], directory=DIRECTORY)
        assert self.steps.mock_calls[0] == mock.call.report(["--no-report", "--no-security"], directory=DIRECTORY)
        assert self.steps.run_tee.call_count == len(perftest.get_benchmarks(DIRECTORY))
        assert self.steps.run_interactive.call_args_list[-2:] == [
            mock.call([str(script)], check=False) for script in (perftest.GEEKBENCH_SCRIPT, perftest.PTS_SCRIPT)]

    def test_main_fails(self) -> None:
        """A failing benchmark does not prevent running the others, and it is reported in the end."""
        self.steps.run_tee.side_effect = lambda command, _: int(command[0] == "mbw")
        with pytest.raises(SystemExit, match=r"^Failed benchmarks: mbw\.txt$"):
            perftest.main([], directory=DIRECTORY)
        self.steps.run_interactive.assert_called_with([str(perftest.PTS_SCRIPT)], check=False)

    def test_missing_tools(self) -> None:
        """Benchmarks that are not installed are skipped."""
        self.tool_exists.return_value = False
        assert perftest.run_benchmarks(DIRECTORY) == []
        assert perftest.run_suites() == []
        self.steps.run_tee.assert_not_called()
        self.steps.run_interactive.assert_called_once_with([str(perftest.GEEKBENCH_SCRIPT)], check=False)

    def test_scripts_exist(self) -> None:
        """The scripts that are run exist and are executable."""
        for script in (perftest.GEEKBENCH_DOWNLOAD_SCRIPT, perftest.GEEKBENCH_SCRIPT, perftest.PTS_SCRIPT):
            with self.subTest(script=script.name):
                assert script.stat().st_mode & 0o100
