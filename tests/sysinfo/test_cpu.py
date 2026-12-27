"""Tests for ./agx_scripts/sysinfo/cpu.py."""

import unittest

from agx_scripts.sysinfo import cpu


class TestCPU(unittest.TestCase):
    """Tests for the CPU information."""

    def test_amd_microarchitecture(self) -> None:
        """AMD CPU microarchitectures are identified from the family and model."""
        assert cpu.amd_microarchitecture(0x17, 0x31) == "Zen 2"
        assert cpu.amd_microarchitecture(0x17, 0x08) == "Zen+"
        assert cpu.amd_microarchitecture(0x19, 0x21) == "Zen 3"
        assert cpu.amd_microarchitecture(0x19, 0x61) == "Zen 4"
        assert cpu.amd_microarchitecture(0x1A, 0x44) == "Zen 5"
        assert cpu.amd_microarchitecture(0x10, 0x00) is None

    def test_arm_core_name(self) -> None:
        """ARM cores are identified from /proc/cpuinfo."""
        assert cpu.arm_core_name({"CPU implementer": "0x41", "CPU part": "0xd82"}) == "Cortex-X4"
        assert cpu.arm_core_name({"CPU implementer": "0x51", "CPU part": "0x001"}) == "Qualcomm part 0x1"
        assert cpu.arm_core_name({}) is None

    def test_parse_cpuinfo(self) -> None:
        """/proc/cpuinfo is parsed per processor."""
        entries = cpu.parse_cpuinfo("processor\t: 0\nmodel name\t: CPU A\n\nprocessor\t: 1\nmodel name\t: CPU B\n")
        assert [entry["model name"] for entry in entries] == ["CPU A", "CPU B"]

    def test_x86_64_isa_level(self) -> None:
        """The x86-64 microarchitecture level is determined from the CPU flags."""
        v2 = {"cx16", "lahf_lm", "popcnt", "sse4_1", "sse4_2", "ssse3"}
        v3 = v2 | {"avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "abm", "movbe", "xsave"}
        v4 = v3 | {"avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"}
        assert cpu.x86_64_isa_level(set()) == "x86-64"
        assert cpu.x86_64_isa_level(v2) == "x86-64-v2"
        assert cpu.x86_64_isa_level(v3) == "x86-64-v3"
        assert cpu.x86_64_isa_level(v4) == "x86-64-v4"
        assert cpu.x86_64_isa_level(v4 - {"avx2"}) == "x86-64-v2"
