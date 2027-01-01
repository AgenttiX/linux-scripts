"""Tests for ./agx_scripts/wifi/disable_powersave.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.wifi import disable_powersave
from agx_scripts.wifi.interfaces import WirelessInterface


class DisablePowersaveTestCase(unittest.TestCase):
    """Tests for the power saving helper functions."""

    def test_conf_sorts_after_ubuntu_default(self) -> None:
        """Check that the config overrides Ubuntu's default, as NetworkManager reads the files alphabetically."""
        assert disable_powersave.NM_CONF.name > "default-wifi-powersave-on.conf"

    def test_main(self) -> None:
        """Check that only the given existing interfaces are configured."""
        wlan0, wlan1 = (WirelessInterface(name=f"wlan{i}", phy=f"phy{i}", driver=None, usb_id=None) for i in range(2))
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
            mock.patch.object(disable_powersave, "list_wireless_interfaces", return_value=[wlan0, wlan1]),
            mock.patch.object(disable_powersave, "rerun_as_root") as rerun,
            mock.patch.object(disable_powersave, "disable_powersave") as disable,
            mock.patch.object(disable_powersave, "print_status") as print_status,
        ):
            for argv in ([], ["wlan2"]):
                with self.subTest(argv=argv), pytest.raises(SystemExit):
                    disable_powersave.main(argv)
            disable_powersave.main(["--status"])
            print_status.assert_called_once_with([wlan0, wlan1])
            rerun.assert_not_called()
            disable.assert_not_called()
            disable_powersave.main(["wlan1"])
            assert rerun.call_args.args[1] == ["wlan1"]
            disable.assert_called_once_with([wlan1])

    def test_nm_conf_content(self) -> None:
        """Check that the config matches the interfaces and disables power saving."""
        content = disable_powersave.nm_conf_content(["wlx2", "wlx1"])
        assert "\n[connection-wifi-powersave-off]\n" in content
        assert "\nmatch-device=interface-name:wlx1,interface-name:wlx2\n" in content
        assert content.endswith("\nwifi.powersave=2\n")

    def test_parse_iw_power_save(self) -> None:
        """Check the parsing of ``iw dev <iface> get power_save``."""
        assert disable_powersave.parse_iw_power_save("Power save: on\n") is True
        assert disable_powersave.parse_iw_power_save("Power save: off") is False
        assert disable_powersave.parse_iw_power_save("command failed: Operation not supported (-95)") is None

    def test_parse_nm_powersave(self) -> None:
        """Check the parsing of the ``802-11-wireless.powersave`` value."""
        assert disable_powersave.parse_nm_powersave("0") == 0
        assert disable_powersave.parse_nm_powersave("default") == 0
        assert disable_powersave.parse_nm_powersave("enable") == 3
        assert disable_powersave.parse_nm_powersave("3 (enable)") == 3
        assert disable_powersave.parse_nm_powersave("") is None

    def test_write_nm_conf(self) -> None:
        """Check that the config is written, and that an up-to-date config is not rewritten."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = pathlib.Path(tmp_dir) / "test.conf"
            assert disable_powersave.write_nm_conf(["wlx1"], path)
            assert path.read_text() == disable_powersave.nm_conf_content(["wlx1"], name="test")
            assert path.stat().st_mode & 0o777 == 0o644
            assert not disable_powersave.write_nm_conf(["wlx1"], path)
            assert disable_powersave.write_nm_conf(["wlx2"], path)
