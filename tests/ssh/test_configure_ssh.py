"""Tests for ./agx_scripts/ssh/configure_ssh.py."""

import hashlib
import io
import pathlib
import stat
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.ssh import configure_ssh
from tests.helpers import REPO_PATH


def create_archive(files: dict[str, bytes]) -> bytes:
    """Create a .tar.gz archive.

    :param files: names and contents of the files
    :return: content of the archive
    """
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, content in files.items():
            info = tarfile.TarInfo(f"sga_linux_amd64/{name}")
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


class ConfigureSSHTestCase(unittest.TestCase):
    """Tests for configuring the SSH client. No commands are run."""

    config_dir: pathlib.Path
    ssh_dir: pathlib.Path

    def setUp(self) -> None:
        """Create a private config directory in a temporary directory."""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.config_dir = pathlib.Path(temp_dir.name) / "private-scripts" / "ssh"
        self.config_dir.mkdir(parents=True)
        self.ssh_dir = pathlib.Path(temp_dir.name) / "home" / ".ssh"
        patcher = mock.patch("builtins.print")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_extract_guardian_agent(self) -> None:
        """Only the known files are extracted, and a missing or modified file is an error."""
        with mock.patch.object(
                configure_ssh, "GUARDIAN_AGENT_FILES", {"sga-ssh": hashlib.sha256(b"good").hexdigest()}):
            archive = create_archive({"sga-ssh": b"good", "other": b"x"})
            assert configure_ssh.extract_guardian_agent(archive) == {"sga-ssh": b"good"}
            for files in ({"sga-ssh": b"bad"}, {"other": b"x"}):
                with self.subTest(files=files), pytest.raises(SystemExit, match="sga-ssh"):
                    configure_ssh.extract_guardian_agent(create_archive(files))

    def test_link_configs(self) -> None:
        """The configs for OpenSSH 10 are linked only if they are supported."""
        source = REPO_PATH / "agx_scripts" / "ssh"
        # A link to the old location of the configs is replaced.
        (self.config_dir / "config.d").symlink_to(self.config_dir / "missing")
        for version, linked in ((10, True), (9, False), (11, True), (None, False)):
            with self.subTest(version=version):
                configure_ssh.link_configs(self.config_dir, self.ssh_dir, version)
                assert self.ssh_dir.resolve() == self.config_dir.resolve()
                assert (self.ssh_dir / "config.d").resolve() == source / "config.d"
                assert (self.ssh_dir / "config.d" / "general.conf").is_file()
                for name in ("openssh10.conf", "openssh10-crypto.conf"):
                    assert (self.ssh_dir / name).is_symlink() is linked
                    assert (self.ssh_dir / name).is_file() is linked
        assert stat.S_IMODE((self.ssh_dir / "controlmasters").stat().st_mode) == 0o700

    def test_main_missing_config(self) -> None:
        """A missing private repository is an error before anything is changed."""
        with (
            mock.patch.object(configure_ssh, "require_not_root"),
            mock.patch.object(configure_ssh, "has_sudo") as has_sudo,
            pytest.raises(SystemExit, match="not found"),
        ):
            configure_ssh.main(["nonexistent-repository"])
        has_sudo.assert_not_called()

    def test_openssh_version(self) -> None:
        """The major version is parsed from the output of SSH."""
        for stderr, expected in (
            ("OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026\n", 10),
            ("OpenSSH_9.6p1 Ubuntu-3ubuntu13, OpenSSL 3.0.13 30 Jan 2024\n", 9),
            ("Dropbear v2025.88\n", None),
        ):
            result = subprocess.CompletedProcess(["ssh", "-V"], 0, "", stderr)
            with (
                self.subTest(stderr=stderr),
                mock.patch.object(configure_ssh, "command_exists", return_value=True),
                mock.patch("subprocess.run", return_value=result),
            ):
                assert configure_ssh.openssh_version() == expected

    def test_set_permissions(self) -> None:
        """Only the current user can access the private configs, and missing files are skipped."""
        config = self.config_dir / "config"
        config.touch(0o664)
        configure_ssh.set_permissions(self.config_dir)
        assert stat.S_IMODE(self.config_dir.stat().st_mode) == 0o700
        assert stat.S_IMODE(config.stat().st_mode) == 0o600
