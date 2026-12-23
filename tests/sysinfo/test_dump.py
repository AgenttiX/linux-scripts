"""Tests for ./sysinfo/dump.py."""

import collections
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

from sysinfo import dump

PYTHON: str = sys.executable


class DumpTestCase(unittest.TestCase):
    """Tests for saving the output of system information tools."""

    def setUp(self) -> None:
        """Create a temporary output directory and capture the printed text."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stdout: io.StringIO = self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_copy_files(self) -> None:
        """Files in /proc are copied in full, and missing files do not prevent copying the others."""
        dump.copy_files(self.directory, {"/nonexistent": "missing.txt", "/proc/cpuinfo": "cpuinfo.txt"})
        assert (self.directory / "cpuinfo.txt").stat().st_size > 0
        assert not (self.directory / "missing.txt").exists()
        assert "/nonexistent" in self.stdout.getvalue()

    def test_copy_samba_logs(self) -> None:
        """The Samba logs are copied without the cores folder."""
        log_dir = self.directory / "samba"
        (log_dir / "cores").mkdir(parents=True)
        (log_dir / "log.smbd").write_text("test")
        output = self.directory / "output"
        output.mkdir()
        dump.copy_samba_logs(output, log_dir)
        assert [path.name for path in (output / "samba").iterdir()] == ["log.smbd"]

    def test_dump_raid(self) -> None:
        """The details of each RAID device are saved."""
        with mock.patch.object(dump, "tool_exists", return_value=True), \
                mock.patch.object(dump, "run_cmd", return_value="ARRAY /dev/md0 UUID=1\nARRAY /dev/md1 UUID=2\n"), \
                mock.patch.object(dump, "run_to_file", return_value=0) as run_to_file:
            dump.dump_raid(self.directory)
        assert [call.args[0] for call in run_to_file.call_args_list] == [
            ["sudo", "mdadm", "--detail", "/dev/md0"], ["sudo", "mdadm", "--detail", "/dev/md1"]]
        assert (self.directory / "mdadm.txt").exists()

    def test_dump_storage(self) -> None:
        """Both hdparm and smartctl are run for each disk, even if they fail."""
        with mock.patch.object(dump, "tool_exists", return_value=True), \
                mock.patch.object(dump, "run_cmd", return_value="/dev/sda -d scsi # /dev/sda, SCSI device\n"), \
                mock.patch.object(dump, "run_to_file", return_value=1) as run_to_file:
            dump.dump_storage(self.directory)
        assert [call.args[0] for call in run_to_file.call_args_list] == [
            ["sudo", "hdparm", "-I", "/dev/sda"], ["sudo", "smartctl", "--all", "/dev/sda"]]
        assert (self.directory / "hdparm" / "sda.txt").exists()
        assert (self.directory / "smartctl" / "sda.txt").exists()
        assert "Checking smartctl data for /dev/sda failed" in self.stdout.getvalue()

    def test_filenames(self) -> None:
        """The output files have the expected names and do not overwrite each other."""
        assert dump.Dump(("sudo fdisk -l",)).filename == "fdisk.txt"
        assert dump.Dump(("lsb_release -a",)).filename == "lsb_release.txt"
        names = [
            "basic.txt", "mdadm.txt", *dump.FILES.values(),
            *(item.filename for item in (*dump.ROOT_DUMPS, *dump.USER_DUMPS))]
        assert [name for name, count in collections.Counter(names).items() if count > 1] == []

    def test_no_sudo_in_user_dumps(self) -> None:
        """The commands that are run after the root commands do not ask for the sudo password."""
        assert not any(command.startswith("sudo") for item in dump.USER_DUMPS for command in item.commands)

    def test_parse_mdadm_scan(self) -> None:
        """RAID devices are parsed and other lines are ignored."""
        text = "ARRAY /dev/md0 metadata=1.2 UUID=1:2\n   devices=/dev/sda1\nARRAY /dev/md/test UUID=3\n\n"
        assert dump.parse_mdadm_scan(text) == ["/dev/md0", "/dev/md/test"]
        assert dump.parse_mdadm_scan("") == []

    def test_parse_smartctl_scan(self) -> None:
        """Storage devices are parsed without comments and duplicates."""
        text = (
            "# comment\n/dev/nvme0 -d nvme # /dev/nvme0, NVMe device\n"
            "/dev/bus/0 -d megaraid,0 # first\n/dev/bus/0 -d megaraid,1 # second\n")
        assert dump.parse_smartctl_scan(text) == ["/dev/nvme0", "/dev/bus/0"]

    def test_run_dump(self) -> None:
        """The outputs of all the commands are saved in order with headers, even if a command fails."""
        failing = f"{PYTHON} -c 'import sys; print(1, flush=True); print(2, file=sys.stderr); sys.exit(3)'"
        item = dump.Dump((failing, "echo end"), output="out.txt", headers=True)
        dump.run_dump(item, self.directory)
        assert (self.directory / "out.txt").read_text() == f"$ {failing}\n1\n2\n\n$ echo end\nend\n"
        assert "failed with code 3" in self.stdout.getvalue()

    def test_run_dump_missing(self) -> None:
        """No file is created for missing tools."""
        dump.run_dump(dump.Dump(("sudo nonexistent-tool -a",)), self.directory)
        assert list(self.directory.iterdir()) == []
        assert '"nonexistent-tool" was not found' in self.stdout.getvalue()

    def test_run_dump_ok_codes(self) -> None:
        """Expected return codes are not reported as failures."""
        dump.run_dump(dump.Dump(("false",), ok_codes=frozenset({0, 1})), self.directory)
        assert "failed" not in self.stdout.getvalue()

    def test_write_basic_info(self) -> None:
        """The basic information contains the kernel version."""
        dump.write_basic_info(self.directory)
        assert "Linux" in (self.directory / "basic.txt").read_text()
