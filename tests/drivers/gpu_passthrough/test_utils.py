"""Tests for ./agx_scripts/drivers/gpu_passthrough/utils.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers.gpu_passthrough import utils

MEMINFO = "MemTotal:       131072000 kB\nHugepagesize:       2048 kB\nHugetlb:               0 kB\n"


class GpuPassthroughUtilsTestCase(unittest.TestCase):
    """Tests for the shared code. Only temporary files are changed."""

    def setUp(self) -> None:
        """Replace the system paths with temporary files."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.hugepages: pathlib.Path = self.directory / "nr_hugepages"
        self.compact: pathlib.Path = self.directory / "compact_memory"
        meminfo = self.directory / "meminfo"
        meminfo.write_text(MEMINFO)
        self.enterContext(mock.patch.multiple(
            utils, HUGEPAGES_PATH=self.hugepages, COMPACT_MEMORY_PATH=self.compact,
            MEMINFO_PATH=meminfo, CPU_DIR=self.directory))

    def test_allocate_hugepages(self) -> None:
        """Check that the memory is not compacted if the allocation succeeds immediately."""
        utils.allocate_hugepages(16384)
        assert self.hugepages.read_text() == "8192\n"
        assert not self.compact.exists()

    def test_allocate_hugepages_retry(self) -> None:
        """Check that the memory is compacted until the allocation succeeds."""
        with mock.patch.object(utils, "read_int", side_effect=[100, 8192, 8192]):
            utils.allocate_hugepages(16384)
        assert self.compact.read_text() == "1\n"
        assert self.hugepages.read_text() == "8192\n"

    def test_allocate_hugepages_fails(self) -> None:
        """Check that the allocation is reverted if there is not enough memory."""
        with (
            mock.patch.object(utils, "read_int", return_value=100),
            pytest.raises(SystemExit, match="100 / 8192"),
        ):
            utils.allocate_hugepages(16384)
        assert self.hugepages.read_text() == "0\n"

    def test_default_cpu_governor(self) -> None:
        """Check that an available governor is selected."""
        path = self.directory / "cpu0" / "cpufreq" / "scaling_available_governors"
        path.parent.mkdir(parents=True)
        for available, expected in (
            ("conservative ondemand userspace powersave performance schedutil", "ondemand"),
            ("powersave performance schedutil", "schedutil"),
            ("performance powersave", "powersave"),
        ):
            with self.subTest(available=available):
                path.write_text(f"{available}\n")
                assert utils.default_cpu_governor() == expected

    def test_hugepage_count(self) -> None:
        """Check the number of pages for different page sizes."""
        assert utils.hugepage_count(16384, MEMINFO) == 8192
        assert utils.hugepage_count(16384, "Hugepagesize:    1048576 kB") == 16
        with pytest.raises(SystemExit, match="huge pages"):
            utils.hugepage_count(16384, "")

    def test_set_cpu_governor(self) -> None:
        """Check that the governor is set for all CPUs."""
        paths = [self.directory / f"cpu{i}" / "cpufreq" / "scaling_governor" for i in range(2)]
        for path in paths:
            path.parent.mkdir(parents=True)
            path.write_text("ondemand\n")
        utils.set_cpu_governor("performance")
        assert [path.read_text() for path in paths] == ["performance\n"] * 2
