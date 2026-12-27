"""Tests for ./agx_scripts/install/apparmor.py."""

import pathlib
import tempfile
import textwrap
import unittest
from unittest import mock

from agx_scripts.install import apparmor
from agx_scripts.install import utils as install_utils


class AppArmorTestCase(unittest.TestCase):
    """Tests for the AppArmor configuration."""

    def test_userns_not_restricted(self) -> None:
        """Check that no AppArmor profile is installed when user namespaces are not restricted."""
        with tempfile.TemporaryDirectory() as temp_dir:
            sysctl = pathlib.Path(temp_dir) / "sysctl"
            sysctl.write_text("0\n")
            with (
                mock.patch.object(apparmor, "APPARMOR_USERNS_SYSCTL", sysctl),
                mock.patch.object(install_utils, "run") as run,
            ):
                apparmor.fix_unprivileged_userns()
            run.assert_not_called()

    def test_userns_fix(self) -> None:
        """Check that the AppArmor profiles are written once with the correct mode."""
        with tempfile.TemporaryDirectory() as temp_dir:
            sysctl = pathlib.Path(temp_dir) / "sysctl"
            sysctl.write_text("1\n")
            apparmor_d = pathlib.Path(temp_dir) / "apparmor.d"
            with (
                mock.patch.object(apparmor, "APPARMOR_USERNS_SYSCTL", sysctl),
                mock.patch.object(apparmor, "APPARMOR_D_PATH", apparmor_d),
                mock.patch.object(install_utils, "run") as run,
            ):
                apparmor.fix_unprivileged_userns()
                for name, app_path in apparmor.APPARMOR_USERNS_APPS.items():
                    profile = apparmor_d / name
                    assert profile.read_text() == apparmor.apparmor_userns_profile(name, app_path)
                    assert profile.stat().st_mode & 511 == 420
                run.assert_called_once_with(["systemctl", "reload", "apparmor"])
                # The profiles are not rewritten and AppArmor is not reloaded if they're already up to date.
                apparmor.fix_unprivileged_userns()
                run.assert_called_once()

    def test_userns_profile(self) -> None:
        """Check the content of a generated AppArmor profile."""
        assert apparmor.apparmor_userns_profile("bwrap", "/usr/bin/bwrap") == textwrap.dedent("""\
            abi <abi/4.0>,
            include <tunables/global>

            profile bwrap /usr/bin/bwrap flags=(unconfined) {
              userns,
              include if exists <local/bwrap>
            }
            """)
