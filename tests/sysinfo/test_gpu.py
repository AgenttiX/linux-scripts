"""Tests for ./agx_scripts/sysinfo/gpu.py."""

import contextlib
import dataclasses
import io
import pathlib
import typing as tp
import unittest
from unittest import mock

from agx_scripts.sysinfo import gpu, models


class TestGPU(unittest.TestCase):
    """Tests for the GPU identification helpers."""

    def test_amd_architecture(self) -> None:
        """AMD GPU architectures are identified from the LLVM target or the codename."""
        assert gpu.amd_architecture("gfx906", None) == "GCN 5 (Vega)"
        assert gpu.amd_architecture("gfx90a", None) == "CDNA 2"
        assert gpu.amd_architecture("gfx1100", None) == "RDNA 3"
        assert gpu.amd_architecture("gfx1151", None) == "RDNA 3.5"
        assert gpu.amd_architecture("gfx1201", None) == "RDNA 4"
        assert gpu.amd_architecture(None, "Navi 21") == "RDNA 2"

    def test_nvidia_vram_type(self) -> None:
        """NVIDIA VRAM types are inferred from the model name."""
        assert gpu.nvidia_vram_type("NVIDIA GeForce RTX 3090") == "GDDR6X (inferred from the model)"
        assert gpu.nvidia_vram_type("NVIDIA RTX A4000") == "GDDR6 (inferred from the model)"
        assert gpu.nvidia_vram_type("NVIDIA GeForce RTX 5090") == "GDDR7 (inferred from the model)"
        assert gpu.nvidia_vram_type("Unknown GPU") is None


class TestMain(unittest.TestCase):
    """Tests for printing the information."""

    def test_main(self) -> None:
        """The GPUs, displays and notes are printed, also when some of the tools are not available."""
        outputs = {
            "glxinfo": "name of display: :0\nserver glx vendor string: SGI\nOpenGL vendor string: AMD\n",
            "lspci": "01:00.0 VGA compatible controller: Test\n\tKernel modules: amdgpu\n",
        }

        def get_gpus(_: list[str] | None, notes: list[str]) -> list[models.GPUInfo]:
            notes.append("Test note")
            fields: dict[str, tp.Any] = {field.name: None for field in dataclasses.fields(models.GPUInfo)}
            fields.update(name="Test GPU", pci_address="0000:01:00.0")
            return [models.GPUInfo(**fields)]

        with (
            contextlib.redirect_stdout(io.StringIO()) as stdout,
            mock.patch.object(gpu, "get_gpus", side_effect=get_gpus),
            mock.patch.object(gpu, "get_kernel_log", return_value=None),
            mock.patch.object(gpu, "run_cmd", side_effect=lambda command: outputs.get(command[0])),
        ):
            gpu.main([])
        text = stdout.getvalue()
        assert "Test GPU:\n" in text
        assert "  Kernel modules: amdgpu\n" in text
        assert "server glx vendor string: SGI\nOpenGL vendor string: AMD\n" in text
        assert "name of display" not in text
        assert "\nActive monitors\nNot available\n" in text
        assert text.endswith("- Test note\n")


class TestGPUUnlock(unittest.TestCase):
    """Tests for the NVIDIA GPU unlock check."""

    ADDR = "0000:01:00.0"

    def check(self, log: list[str] | None, module_loaded: bool = True) -> str:
        """Run the check with a mocked gpu_unlock module status."""
        with mock.patch.object(pathlib.Path, "exists", return_value=module_loaded):
            return gpu.check_gpu_unlock(self.ADDR, log)

    def test_unlocked(self) -> None:
        """An unlock message for the GPU is detected, including the resumes."""
        log = [
            f"pci {self.ADDR}: gpu_unlock: stage=claim device=0x2204",
            f"pci {self.ADDR}: gpu_unlock: unlocked",
            f"nvidia {self.ADDR}: gpu_unlock: pass=1/2 attempt=1 ret=0",
            f"nvidia {self.ADDR}: gpu_unlock: unlocked again after resume",
        ]
        assert self.check(log) == "yes (re-applied after 1 resume(s))"

    def test_failed_pass(self) -> None:
        """A failed unlock pass is reported."""
        log = [f"pci {self.ADDR}: gpu_unlock: unlocked", f"nvidia {self.ADDR}: gpu_unlock: pass=1/2 ret=-5"]
        assert "failed" in self.check(log)

    def test_other_gpu(self) -> None:
        """An unlock message of another GPU is not counted."""
        log = ["pci 0000:02:00.0: gpu_unlock: unlocked"]
        assert self.check(log).startswith("no")
        assert "not loaded" in self.check(log, module_loaded=False)

    def test_unreadable_log(self) -> None:
        """An unreadable kernel log gives an unknown status if the module is loaded."""
        assert self.check(None).startswith("unknown")
