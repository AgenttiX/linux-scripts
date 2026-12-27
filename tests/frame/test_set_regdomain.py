"""Tests for ./agx_scripts/frame/set_regdomain.py."""

import pathlib
import tempfile
import types
import unittest

import pytest

from tests.helpers import REPO_PATH, load_module

SCRIPT = REPO_PATH / "agx_scripts" / "frame" / "set_regdomain.py"
set_regdomain: types.ModuleType = load_module("set_regdomain", SCRIPT)

PHY_INFO = """Wiphy phy1
	Band 1:
		Frequencies:
			* 2412.0 MHz [1] (20.0 dBm)
			* 2472.0 MHz [13] (20.0 dBm) (no IR)
			* 2484.0 MHz [14] (disabled)
	Band 2:
		Frequencies:
			* 5180.0 MHz [36] (20.0 dBm)
			* 5260.0 MHz [52] (20.0 dBm) (no IR, radar detection)
	Band 4:
		Frequencies:
			* 5955.0 MHz [1] (disabled)
			* 5975.0 MHz [5] (disabled)
"""

REG_GET_WORLD = """global
country 00: DFS-UNSET
	(2402 - 2472 @ 40), (N/A, 20), (N/A)

phy#0 (self-managed)
country FI: DFS-UNSET
	(2402 - 2437 @ 40), (6, 22), (N/A), AUTO-BW
"""


class SetRegdomainTestCase(unittest.TestCase):
    """Tests for the regulatory domain helper functions."""

    def test_channel_counts(self) -> None:
        """Check that the channels are classified by band and availability."""
        counts = set_regdomain.channel_counts(PHY_INFO)
        assert counts == {
            "2.4 GHz": set_regdomain.BandChannels(usable=1, passive=1, disabled=1),
            "5 GHz": set_regdomain.BandChannels(usable=1, passive=1, disabled=0),
            "6 GHz": set_regdomain.BandChannels(usable=0, passive=0, disabled=2),
        }

    def test_detect_country(self) -> None:
        """Check that the country is detected from the self-managed adapters, and then from the global domain."""
        reg_cls = set_regdomain.RegDomains
        assert set_regdomain.detect_country(set_regdomain.parse_reg_get(REG_GET_WORLD)) == "FI"
        assert set_regdomain.detect_country(reg_cls(global_country="SE", self_managed={})) == "SE"
        assert set_regdomain.detect_country(reg_cls(global_country="00", self_managed={})) is None
        assert set_regdomain.detect_country(reg_cls(global_country="00", self_managed={"phy0": "00"})) is None
        assert set_regdomain.detect_country(
            reg_cls(global_country="00", self_managed={"phy0": "FI", "phy2": "SE"})
        ) is None

    def test_parse_reg_get(self) -> None:
        """Check that the global and self-managed domains are parsed."""
        reg = set_regdomain.parse_reg_get(REG_GET_WORLD)
        assert reg.global_country == "00"
        assert reg.self_managed == {"phy0": "FI"}

    def test_validate_country(self) -> None:
        """Check that the country codes are normalized and invalid ones rejected."""
        assert set_regdomain.validate_country(" fi ") == "FI"
        for invalid in ("00", "FIN", "F", "F1", "", "FI; rm"):
            with self.subTest(country=invalid), pytest.raises(ValueError, match="Invalid country code"):
                set_regdomain.validate_country(invalid)

    def test_write_persistent(self) -> None:
        """Check that the config is written once with the correct content and permissions."""
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "cfg80211-regdom.conf"
            assert set_regdomain.write_persistent("FI", path)
            assert "options cfg80211 ieee80211_regdom=FI\n" in path.read_text()
            assert path.stat().st_mode & 0o777 == 0o644
            assert not set_regdomain.write_persistent("FI", path)
            assert set_regdomain.write_persistent("SE", path)
            assert "ieee80211_regdom=SE" in path.read_text()
            assert sorted(p.name for p in pathlib.Path(tmp).iterdir()) == ["cfg80211-regdom.conf"]
