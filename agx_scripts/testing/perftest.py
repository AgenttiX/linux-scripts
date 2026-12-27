#!/usr/bin/env -S uv run
"""Run performance benchmarks and save the results together with the system information.

The results are saved to ``reports/report/`` in the repository root. Its old contents are removed.
Geekbench uploads its results to the Geekbench Browser.

Should be run as a normal user. Uses sudo for the steps that require root privileges.

Usage: ``./agx_scripts/testing/perftest.py``, or ``uv run -m agx_scripts.testing.perftest`` in the repository directory.
"""

import argparse
from dataclasses import dataclass
import logging
import os
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.testing import report
from agx_scripts.utils.download import download_file
from agx_scripts.utils.misc import line_buffer_stdout, print_info
from agx_scripts.utils.paths import REPORT_DIR
from agx_scripts.utils.root import alert_if_root
from agx_scripts.utils.run import run_interactive, run_tee, tool_exists

logger: logging.Logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Benchmark:
    """A benchmark command, the output of which is saved to a file."""

    command: tuple[str, ...]
    #: Name of the output file
    output: str


#: Speedtest is not installed here, as its repository is not kept up to date with the latest Ubuntu versions.
#: Wget is needed by the Geekbench download script.
DEPENDENCIES: tuple[str, ...] = ("sysbench", "stress-ng", "wget")
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent
GEEKBENCH_DOWNLOAD_SCRIPT: pathlib.Path = SCRIPT_DIR / "geekbench" / "download_geekbench.sh"
GEEKBENCH_SCRIPT: pathlib.Path = SCRIPT_DIR / "geekbench" / "geekbench.sh"
PTS_DEB: pathlib.Path = SCRIPT_DIR / "phoronix-test-suite_10.8.4_all.deb"
PTS_SCRIPT: pathlib.Path = SCRIPT_DIR / "pts" / "pts.sh"
PTS_URL: str = f"https://phoronix-test-suite.com/releases/repo/pts.debian/files/{PTS_DEB.name}"


def get_benchmarks(directory: pathlib.Path) -> list[Benchmark]:
    """Get the benchmarks that are run directly by this script.

    7-Zip benchmarks are managed by the Phoronix Test Suite.

    :param directory: output directory
    :return: benchmarks
    """
    # https://unix.stackexchange.com/a/597660
    sysbench = (
        "sysbench", "memory", f"--threads={os.cpu_count() or 1}",
        "--memory-access-mode=rnd", "--memory-hugetlb=off", "--memory-oper=read",
    )
    return [
        Benchmark(("clpeak", "--xml-file", str(directory / "clpeak.xml")), "clpeak.txt"),
        Benchmark(("cryptsetup", "benchmark"), "cryptsetup.txt"),
        Benchmark(("gocryptfs", "-speed"), "gocryptfs.txt"),
        Benchmark(("mbw", "2048"), "mbw.txt"),
        Benchmark(("speedtest",), "speedtest.txt"),
        Benchmark(
            (*sysbench, "--memory-block-size=8K", "--memory-scope=global", "--memory-total-size=500G", "run"),
            "sysbench-memory.txt"),
        Benchmark(
            (*sysbench, "--memory-block-size=8", "--memory-scope=local", "--memory-total-size=100G", "run"),
            "sysbench-memory-worst.txt"),
        # TODO: Passmark
    ]


def install_pts() -> None:
    """Install the Phoronix Test Suite if necessary, and update its test information."""
    if shutil.which("phoronix-test-suite") is None:
        print_info("Installing the Phoronix Test Suite.")
        try:
            download_file(PTS_URL, PTS_DEB)
        except OSError as e:
            print_info(f"Downloading the Phoronix Test Suite failed: {e}")
            return
        apt.install([str(PTS_DEB)])
        if not tool_exists("phoronix-test-suite"):
            return
        run_interactive(["phoronix-test-suite", "openbenchmarking-login"], check=False)
        run_interactive(["phoronix-test-suite", "batch-setup"], check=False)
    run_interactive(["phoronix-test-suite", "openbenchmarking-refresh"], check=False)


def run_benchmarks(directory: pathlib.Path) -> list[str]:
    """Run the benchmarks that are available.

    :param directory: output directory
    :return: names of the output files of the failed benchmarks
    """
    failed: list[str] = []
    for benchmark in get_benchmarks(directory):
        if not tool_exists(benchmark.command[0]):
            continue
        print_info(f"Running {' '.join(benchmark.command)}")
        if run_tee(benchmark.command, directory / benchmark.output):
            print_info(f"Running {benchmark.command[0]} failed.")
            failed.append(benchmark.output)
    return failed


def run_suites() -> list[str]:
    """Run the scripts of the benchmark suites, which save their own output.

    :return: names of the failed scripts
    """
    scripts = [GEEKBENCH_SCRIPT]
    if tool_exists("phoronix-test-suite"):
        scripts.append(PTS_SCRIPT)
    return [script.name for script in scripts if run_interactive([str(script)], check=False)]


def main(argv: list[str] | None = None, directory: pathlib.Path = REPORT_DIR) -> None:
    """Install and run the benchmarks.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :param directory: output directory. Its old contents are removed.
    :raises SystemExit: if installing the dependencies or some of the benchmarks fails
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args(argv)
    alert_if_root(fail=True)
    line_buffer_stdout()

    # This has to be first, as it updates the package lists and cleans the output directory.
    report.main(["--no-report", "--no-security"], directory=directory)
    apt.install(DEPENDENCIES)
    if run_interactive([str(GEEKBENCH_DOWNLOAD_SCRIPT)], check=False):
        print_info("Downloading Geekbench failed. Using only the versions that are already available.")
    install_pts()

    failed = [*run_benchmarks(directory), *run_suites()]
    print_info(f"The results are in {directory}")
    if failed:
        raise SystemExit(f"Failed benchmarks: {', '.join(failed)}")


if __name__ == "__main__":
    main()
