"""Tests for ./agx_scripts/frame/disable_powersave.py."""

import pathlib
import tempfile
import types
import unittest

from tests.helpers import REPO_PATH, load_module

SCRIPT = REPO_PATH / "agx_scripts" / "frame" / "disable_powersave.py"
disable_powersave: types.ModuleType = load_module("disable_powersave", SCRIPT)


class DisablePowersaveTestCase(unittest.TestCase):
    """Tests for the power saving helper functions."""

    def test_conf_sorts_after_ubuntu_default(self) -> None:
        """Check that the config overrides Ubuntu's default, as NetworkManager reads the files alphabetically."""
        assert disable_powersave.NM_CONF.name > "default-wifi-powersave-on.conf"

    def test_nm_conf_content(self) -> None:
        """Check that the config matches the interfaces and disables power saving."""
        content = disable_powersave.nm_conf_content(["wlx2", "wlx1"])
        assert "\n[connection-steam-frame-wifi-powersave]\n" in content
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
            path = pathlib.Path(tmp_dir) / "steam-frame-wifi-powersave.conf"
            assert disable_powersave.write_nm_conf(["wlx1"], path)
            assert path.read_text() == disable_powersave.nm_conf_content(["wlx1"])
            assert path.stat().st_mode & 0o777 == 0o644
            assert not disable_powersave.write_nm_conf(["wlx1"], path)
            assert disable_powersave.write_nm_conf(["wlx2"], path)
