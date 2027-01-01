"""Tests for ./agx_scripts/drivers/gpu_passthrough/__main__.py, start.py and stop.py."""

import contextlib
import io
import os
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers.gpu_passthrough import __main__ as gpu_main
from agx_scripts.drivers.gpu_passthrough import start, stop, utils


class GpuPassthroughMainTestCase(unittest.TestCase):
    """Tests for the command-line interface."""

    def setUp(self) -> None:
        """Mock the commands and re-running as root."""
        self.commands: dict[str, mock.MagicMock] = {name: mock.MagicMock() for name in gpu_main.COMMANDS}
        self.enterContext(mock.patch.object(gpu_main, "COMMANDS", self.commands))
        self.rerun: mock.MagicMock = self.enterContext(mock.patch.object(gpu_main, "rerun_as_root"))

    def test_commands(self) -> None:
        """Check that only the given command is run."""
        assert sorted(self.commands) == ["setup", "start", "stop"]
        for name in self.commands:
            with self.subTest(name=name):
                gpu_main.main([name])
                self.rerun.assert_called_with(gpu_main.__file__, [name])
                assert [key for key, command in self.commands.items() if command.called] == [name]
                self.commands[name].reset_mock()

    def test_invalid(self) -> None:
        """Check that a valid command is required before asking for root privileges."""
        for argv in ([], ["invalid"]):
            with (
                self.subTest(argv=argv),
                contextlib.redirect_stderr(io.StringIO()),
                pytest.raises(SystemExit),
            ):
                gpu_main.main(argv)
        self.rerun.assert_not_called()


class StartStopTestCase(unittest.TestCase):
    """Tests for preparing and restoring the host. Nothing is changed on the host."""

    def setUp(self) -> None:
        """Mock the user and everything that changes the system."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.command_exists: mock.MagicMock = self.enterContext(
            mock.patch.object(utils, "command_exists", return_value=True))
        self.steps: mock.MagicMock = mock.MagicMock()
        for module in (start, stop, utils):
            self.enterContext(mock.patch.object(module, "run", self.steps.run))
        self.enterContext(mock.patch.object(utils, "default_cpu_governor", return_value="powersave"))
        for name in ("allocate_hugepages", "free_hugepages", "set_cpu_governor"):
            self.enterContext(mock.patch.object(utils, name, getattr(self.steps, name)))

    def _cpu_calls(self, cpus: str) -> list[mock._Call]:
        return [
            mock.call.run(["systemctl", "set-property", "--runtime", "--", name, f"AllowedCPUs={cpus}"])
            for name in ("user.slice", "system.slice", "init.slice")
        ]

    def test_start(self) -> None:
        """Check the steps and that already detached devices are not an error."""
        start.main()
        assert self.steps.mock_calls == [
            mock.call.allocate_hugepages(),
            mock.call.set_cpu_governor("performance"),
            mock.call.run(["virsh", "nodedev-detach", "pci_0000_4c_00_0"], check=False),
            mock.call.run(["virsh", "nodedev-detach", "pci_0000_4c_00_1"], check=False),
            mock.call.run(["virsh", "nodedev-detach", "pci_0000_24_00_3"], check=False),
            mock.call.run(["modprobe", "vfio-pci"]),
            *self._cpu_calls("0-23,32-55"),
        ]

    def test_stop(self) -> None:
        """Check that the changes are reverted."""
        stop.main()
        assert self.steps.mock_calls == [
            mock.call.run(["virsh", "nodedev-reattach", "pci_0000_4c_00_0"]),
            mock.call.run(["virsh", "nodedev-reattach", "pci_0000_4c_00_1"]),
            mock.call.run(["virsh", "nodedev-reattach", "pci_0000_24_00_3"]),
            mock.call.free_hugepages(),
            mock.call.set_cpu_governor("powersave"),
            *self._cpu_calls("0-63"),
        ]

    def test_requirements(self) -> None:
        """Check that nothing is changed without root privileges or libvirt."""
        for euid, virsh in ((1000, True), (0, False)):
            self.geteuid.return_value = euid
            self.command_exists.return_value = virsh
            for module in (start, stop):
                with self.subTest(euid=euid, virsh=virsh, module=module.__name__), pytest.raises(SystemExit):
                    module.main()
        assert self.steps.mock_calls == []
