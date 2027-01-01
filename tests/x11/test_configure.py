"""Tests for ./agx_scripts/x11/configure.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.x11 import configure


class ConfigureX11TestCase(unittest.TestCase):
    """Tests for installing the configs."""

    def test_install_configs(self) -> None:
        """Check that all the configs are copied, and that existing files are not changed."""
        with tempfile.TemporaryDirectory() as temp_dir:
            environment_dir = pathlib.Path(temp_dir) / "environment.d"
            xorg_dir = pathlib.Path(temp_dir) / "xorg.conf.d"
            xorg_dir.mkdir()
            other = xorg_dir / "other.conf"
            other.write_text("other")
            configure.install_configs(environment_dir, xorg_dir)

            assert other.read_text() == "other"
            assert [path.name for path in environment_dir.iterdir()] == ["50-refresh-rate.conf"]
            sources = sorted((configure.SCRIPT_DIR / "xorg.conf.d").glob("*.conf"))
            assert sources
            assert sorted(path.name for path in xorg_dir.iterdir()) == sorted(
                ["other.conf", *(path.name for path in sources)])
            for source in sources:
                target = xorg_dir / source.name
                assert target.read_bytes() == source.read_bytes()
                assert target.stat().st_mode & 0o777 == 0o644
