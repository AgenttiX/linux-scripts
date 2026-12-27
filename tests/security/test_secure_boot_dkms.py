"""Tests for ./agx_scripts/security/secure_boot_dkms.py."""

import os
import shutil
import unittest
from unittest import mock

from agx_scripts.security import secure_boot_dkms


class SecureBootDkmsTestCase(unittest.TestCase):
    """Tests for configuring the MOK. No commands are run."""

    def test_use_mortar_key(self) -> None:
        """Only the default lines are replaced."""
        text = "# comment\n# mok_signing_key=/var/lib/dkms/mok.key\n# mok_certificate=/var/lib/dkms/mok.pub\nother=1\n"
        expected = (
            '# comment\nmok_signing_key="/etc/mortar/private/db.key"\n'
            'mok_certificate="/etc/mortar/private/db.crt"\nother=1\n')
        assert secure_boot_dkms.use_mortar_key(text) == expected
        assert secure_boot_dkms.use_mortar_key(expected) == expected

    def test_main(self) -> None:
        """The commands depend on whether Mortar is installed."""
        with (
            mock.patch("builtins.print"),
            mock.patch.object(os, "geteuid", return_value=0),
            mock.patch.object(shutil, "which") as which,
            mock.patch.object(secure_boot_dkms, "edit_file") as edit_file,
            mock.patch.object(secure_boot_dkms, "run_interactive") as run,
        ):
            which.return_value = None
            secure_boot_dkms.main()
            edit_file.assert_not_called()
            assert [call.args[0][0] for call in run.call_args_list] == [
                "mokutil", "update-secureboot-policy", "mokutil", "update-initramfs", "update-grub"]
            run.reset_mock()
            which.return_value = "/usr/local/bin/mortar-compilesigninstall"
            secure_boot_dkms.main()
            edit_file.assert_called_once()
            assert [call.args[0][0] for call in run.call_args_list] == ["update-initramfs", "mortar-compilesigninstall"]
