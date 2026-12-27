"""Tests for ./agx_scripts/sysinfo/dump.py."""

import collections
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

from agx_scripts.sysinfo import dump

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
