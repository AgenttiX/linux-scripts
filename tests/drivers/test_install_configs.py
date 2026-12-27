"""Tests for ./agx_scripts/drivers/install_configs.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.drivers import install_configs


class InstallConfigsTestCase(unittest.TestCase):
    """Tests for installing the configs."""

    def test_install_configs(self) -> None:
        """Check that all the configs are copied, and that existing files are not changed."""
        with tempfile.TemporaryDirectory() as temp_dir:
            environment_dir = pathlib.Path(temp_dir) / "environment.d"
            xorg_dir = pathlib.Path(temp_dir) / "xorg.conf.d"
            xorg_dir.mkdir()
            other = xorg_dir / "other.conf"
            other.write_text("other")
            install_configs.install_configs(environment_dir, xorg_dir)

            assert other.read_text() == "other"
            assert [path.name for path in environment_dir.iterdir()] == ["50-refresh-rate.conf"]
            sources = sorted((install_configs.SCRIPT_DIR / "xorg.conf.d").glob("*.conf"))
            assert sources
            for source in sources:
                target = xorg_dir / source.name
                assert target.read_bytes() == source.read_bytes()
                assert target.stat().st_mode & 0o777 == 0o644
            assert not (xorg_dir / "README.md").exists()
