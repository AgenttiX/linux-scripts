"""Tests for ./agx_scripts/sysinfo/gpu_tools.py."""

import textwrap
import unittest

from agx_scripts.sysinfo import gpu_tools

VULKANINFO_OUTPUT: str = textwrap.dedent("""\
    ==========
    VULKANINFO
    ==========

    Devices:
    ========
    GPU0:
    \tapiVersion         = 1.4.335
    \tdriverVersion      = 26.0.8
    \tvendorID           = 0x1002
    \tdeviceID           = 0x66af
    \tdeviceType         = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU
    \tdeviceName         = AMD Radeon VII (RADV VEGA20)
    \tdriverName         = radv
    \tdriverInfo         = Mesa 26.0.8
    GPU1:
    \tvendorID           = 0x10005
    \tdeviceID           = 0x0000
    \tdeviceType         = PHYSICAL_DEVICE_TYPE_CPU
    \tdeviceName         = llvmpipe (LLVM 21.1.8, 256 bits)
""")


class TestGPUTools(unittest.TestCase):
    """Tests for the parsers of GPU tool output."""

    def test_parse_vulkaninfo(self) -> None:
        """The Vulkan devices are parsed from vulkaninfo --summary."""
        devices = gpu_tools.parse_vulkaninfo(VULKANINFO_OUTPUT)
        assert len(devices) == 2
        assert devices[0]["vendorID"] == 0x1002
        assert gpu_tools.strip_vulkan_name(devices[0]["deviceName"]) == "AMD Radeon VII"
        assert gpu_tools.vulkan_driver(devices[0]) == "radv, Mesa 26.0.8, Vulkan 1.4.335"
