"""Tests for ./agx_scripts/sysinfo/ram.py."""

import dataclasses
import json
import textwrap
import typing as tp
import unittest
from unittest import mock

from agx_scripts.sysinfo import ram
from agx_scripts.sysinfo.models import MemoryModule

DMIDECODE_OUTPUT: str = textwrap.dedent("""\
    # dmidecode 3.6
    Getting SMBIOS data from sysfs.
    SMBIOS 3.3.0 present.

    Handle 0x0010, DMI type 16, 23 bytes
    Physical Memory Array
    \tLocation: System Board Or Motherboard
    \tUse: System Memory
    \tError Correction Type: Multi-bit ECC
    \tMaximum Capacity: 512 GB
    \tNumber Of Devices: 2

    Handle 0x0012, DMI type 17, 92 bytes
    Memory Device
    \tTotal Width: 72 bits
    \tData Width: 64 bits
    \tSize: 32 GB
    \tForm Factor: DIMM
    \tLocator: DIMM 0
    \tBank Locator: P0 CHANNEL A
    \tType: DDR4
    \tType Detail: Synchronous Registered (Buffered)
    \tSpeed: 3200 MT/s
    \tManufacturer: Micron Technology
    \tSerial Number: 12345678
    \tPart Number: 36ASF4G72PZ-3G2R1
    \tRank: 2
    \tConfigured Memory Speed: 2933 MT/s

    Handle 0x0013, DMI type 17, 92 bytes
    Memory Device
    \tTotal Width: Unknown
    \tData Width: Unknown
    \tSize: No Module Installed
    \tForm Factor: DIMM
    \tLocator: DIMM 1
    \tBank Locator: P0 CHANNEL B
    \tType: Unknown
""")


def module(locator: str, bank_locator: str, **kwargs: int | str | None) -> MemoryModule:
    """Create a MemoryModule with default values."""
    defaults: dict[str, tp.Any] = {
        "size_bytes": 16 * 1024**3, "mem_type": "DDR5", "type_detail": "Synchronous Unbuffered (Unregistered)",
        "form_factor": "DIMM", "speed": 5600, "configured_speed": 5600, "manufacturer": "Kingston",
        "part_number": "KF556C40-16", "rank": 1, "total_width": 64, "data_width": 64,
    }
    defaults.update(kwargs)
    return ram.memory_module(locator=locator, bank_locator=bank_locator, **defaults)


class TestMemory(unittest.TestCase):
    """Tests for the RAM information."""

    def test_dmidecode(self) -> None:
        """The dmidecode output is parsed, and serial numbers are left out."""
        with mock.patch.object(ram, "run_cmd", return_value=DMIDECODE_OUTPUT):
            modules, array_ecc, slots = ram.memory_from_dmidecode()
        assert array_ecc == "Multi-bit ECC"
        assert slots == 2
        assert modules[0].size == "32 GiB"
        assert modules[0].speed_mts == 3200
        assert modules[0].configured_speed_mts == 2933
        assert modules[0].rank == 2
        assert modules[0].ecc_width
        assert ram.memory_type(modules[:1]) == "DDR4 registered"
        assert modules[1].size == "none"
        assert modules[1].type is None
        assert "12345678" not in json.dumps([dataclasses.asdict(m) for m in modules])

    def test_memory_channels(self) -> None:
        """Memory channels are counted from the different locator formats."""
        amd = [module("DIMM 0", "P0 CHANNEL A"), module("DIMM 1", "P0 CHANNEL A"), module("DIMM 0", "P0 CHANNEL B")]
        assert ram.memory_channels(amd) == 2
        intel = [module("Controller0-ChannelA-DIMM0", "BANK 0"), module("Controller1-ChannelA-DIMM0", "BANK 0")]
        assert ram.memory_channels(intel) == 2
        lenovo = [module("DIMM_A1", "BANK 0"), module("DIMM_B1", "BANK 1"), module("DIMM_A2", "BANK 2")]
        assert ram.memory_channels(lenovo) == 2
        assert ram.memory_channels([module("DIMM 0", "BANK 0")]) is None

    def test_module_summary(self) -> None:
        """Identical modules are grouped."""
        modules = [module("DIMM 0", "P0 CHANNEL A"), module("DIMM 0", "P0 CHANNEL B")]
        expected = "2 x 16 GiB Kingston KF556C40-16, DDR5-5600, DIMM, single-rank, non-ECC"
        assert ram.memory_module_summary(modules) == [expected]


class TestECCErrors(unittest.TestCase):
    """Tests for printing the ECC errors. Nothing is installed."""

    def test_print_ecc_errors(self) -> None:
        """Rasdaemon is installed and enabled only if it's missing."""
        enable = mock.call(["systemctl", "enable", "--now", "rasdaemon"], sudo=True)
        show = [mock.call(["ras-mc-ctl", arg], sudo=True) for arg in ("--print-labels", "--error-count")]
        for installed, expected in ((True, show), (False, [enable, *show])):
            with (
                self.subTest(installed=installed),
                mock.patch.object(ram, "command_exists", return_value=installed),
                mock.patch.object(ram.apt, "ensure_command") as ensure_command,
                mock.patch.object(ram, "run") as run,
            ):
                ram.print_ecc_errors()
                assert ensure_command.called != installed
                assert run.call_args_list == expected


class TestReadMeminfo(unittest.TestCase):
    """Tests for reading /proc/meminfo."""

    def test_read_meminfo(self) -> None:
        """The values are converted to bytes, and the fields that are not sizes are ignored."""
        text = "MemTotal:       2 kB\nActive(anon):  1 kB\nHugePages_Total:   5"
        with mock.patch.object(ram, "read_text", return_value=text):
            assert ram.read_meminfo() == {"MemTotal": 2048, "Active(anon)": 1024}
