"""Tests for ./agx_scripts/sysinfo/iommu.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.sysinfo import iommu


class IOMMUTestCase(unittest.TestCase):
    """Tests for listing the IOMMU groups."""

    def test_format_iommu_groups(self) -> None:
        """PCI devices are described with lspci, and other devices with their names."""
        with mock.patch.object(iommu, "run_cmd", return_value="00:01.0 Host bridge\n") as run_cmd:
            text = iommu.format_iommu_groups({0: ["0000:00:01.0"], 1: ["fd5a0000.usb"]})
        assert text == "IOMMU Group 0:\n\t00:01.0 Host bridge\nIOMMU Group 1:\n\tfd5a0000.usb"
        run_cmd.assert_called_once_with(["lspci", "-nns", "0000:00:01.0"])

    def test_format_without_lspci(self) -> None:
        """The PCI address is shown if lspci is not available."""
        with mock.patch.object(iommu, "run_cmd", return_value=None):
            assert iommu.describe_device("0000:00:01.0") == "0000:00:01.0"

    def test_get_iommu_groups(self) -> None:
        """The groups are sorted numerically."""
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = pathlib.Path(temp_dir)
            for group in ("10", "2"):
                for device in ("0000:00:01.1", "0000:00:01.0"):
                    (directory / group / "devices" / device).mkdir(parents=True)
            groups = iommu.get_iommu_groups(directory)
            assert list(groups) == [2, 10]
            assert groups[2] == ["0000:00:01.0", "0000:00:01.1"]
            assert iommu.get_iommu_groups(directory / "missing") == {}

    def test_main(self) -> None:
        """The groups are printed, and missing groups are reported as an error."""
        with mock.patch.object(iommu, "get_iommu_groups", return_value={3: ["device"]}), \
                contextlib.redirect_stdout(io.StringIO()) as stdout:
            iommu.main([])
        assert stdout.getvalue() == "IOMMU Group 3:\n\tdevice\n"
        with mock.patch.object(iommu, "get_iommu_groups", return_value={}), \
                pytest.raises(SystemExit, match="No IOMMU groups"):
            iommu.main([])
