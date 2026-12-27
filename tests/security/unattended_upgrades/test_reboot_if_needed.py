"""Tests for ./agx_scripts/security/unattended_upgrades/reboot_if_needed.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.security.unattended_upgrades import reboot_if_needed


class RebootIfNeededTestCase(unittest.TestCase):
    """Tests for rebooting. The computer is not rebooted."""

    def test_main(self) -> None:
        """The computer is rebooted only if necessary, and the packages are logged."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch("builtins.print") as print_mock,
            mock.patch.object(reboot_if_needed.subprocess, "run") as run,
        ):
            run_dir = pathlib.Path(temp_dir)
            reboot_if_needed.main(run_dir)
            run.assert_not_called()
            (run_dir / "reboot-required").touch()
            reboot_if_needed.main(run_dir)
            (run_dir / "reboot-required.pkgs").write_text("linux-base\nlibc6\n")
            reboot_if_needed.main(run_dir)
            assert run.call_count == 2
            assert print_mock.call_args_list[0].args[0].endswith("by: unknown packages")
            assert print_mock.call_args_list[1].args[0].endswith("by: linux-base, libc6")

    def test_standalone(self) -> None:
        """The script does not import other modules of this repository, as it's copied elsewhere."""
        assert reboot_if_needed.__file__ is not None
        assert "agx_scripts" not in pathlib.Path(reboot_if_needed.__file__).read_text()
