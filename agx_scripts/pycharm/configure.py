#!/usr/bin/env python3

"""Set the JVM options of the latest PyCharm version that has a config directory.

The IDE has to be restarted for the changes to take effect.
With ``--fix-ssh``, a desktop entry that gives the SSH agent to PyCharm Professional is also installed.

Usage: ``python3 -m agx_scripts.pycharm [--fix-ssh]`` in the repository directory.
"""

import argparse
from collections.abc import Sequence
import os
import pathlib
import re
import socket
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.files import write_atomically
from agx_scripts.utils.links import link_path
from agx_scripts.utils.run import run_interactive, tool_exists

CONFIG_DIR_PATTERN: re.Pattern[str] = re.compile(r"PyCharm(\d+)\.(\d+)")
DESKTOP_FILE: pathlib.Path = pathlib.Path(__file__).resolve().parent / "pycharm-professional.desktop"
MAX_HEAP_MIB = 16384
# The indexing workers run in the same thread pool as the remote development protocol of the IDE.
# If they all get stuck, then the remote sessions hang in "Connecting" even though the SSH connection is fine.
# This has happened on a 64-core server with TeXiFy-IDEA, where each worker gets blocked when running a command.
# Therefore, keep at least half of the CPU cores free of indexing, since the size of the pool is based on them.
MAX_INDEXER_THREADS = 16
# Hosts where the Vulkan renderer of the JetBrains Runtime is disabled.
# On agx-z2e-kubuntu, vLLM leaves only a few hundred MB of VRAM free on the GPU that renders the desktop.
# The renderer can then fail to allocate the window image when the window is resized,
# which crashes the IDE with "Vulkan assertion failed: image" in VKSurfaceData.c.
# Setting the option here overrides the default of the PyCharm snap, as the user vmoptions are applied last.
VULKAN_DISABLED_HOSTS: frozenset[str] = frozenset({"agx-z2e-kubuntu"})


def fix_ssh() -> None:
    """Install a desktop entry that starts PyCharm Professional with access to the SSH agent.

    This was an experiment to fix the use of TPM SSH keys with PyCharm Professional.
    It turned out not to work, since PyCharm is using its own SSH implementation.

    :raises CalledProcessError: if the desktop file is not valid
    """
    if tool_exists("desktop-file-validate"):
        print("Validating the desktop file.")
        run_interactive(["desktop-file-validate", str(DESKTOP_FILE)])
    link_path(pathlib.Path.home() / ".local" / "share" / "applications" / DESKTOP_FILE.name, DESKTOP_FILE)


def heap_size_mib(mem_bytes: int) -> int:
    """Get the largest allowed heap size, which is a power of two and at most half of the RAM.

    :param mem_bytes: total RAM in bytes
    :return: heap size in MiB
    """
    heap_mib = MAX_HEAP_MIB
    while heap_mib * 1024 ** 2 * 2 > mem_bytes:
        heap_mib //= 2
    return heap_mib


def host_options(hostname: str) -> list[tuple[str, str]]:
    """Get the options that are specific to the host.

    :param hostname: hostname of the computer
    :return: option prefixes and values, see :func:`set_option`
    """
    if hostname in VULKAN_DISABLED_HOSTS:
        return [("-Dsun.java2d.vulkan=", "false")]
    return []


def indexer_threads(cpu_count: int) -> int:
    """Get the number of indexing threads.

    :param cpu_count: number of available CPU cores
    :return: number of threads
    """
    return max(1, min(cpu_count // 2, MAX_INDEXER_THREADS))


def latest_config_dir(jetbrains_dir: pathlib.Path) -> pathlib.Path | None:
    """Get the config directory of the latest PyCharm version. This excludes e.g. PyCharm2026.3-backup.

    :param jetbrains_dir: directory of the JetBrains configs
    :return: config directory, or None if there are none
    """
    if not jetbrains_dir.is_dir():
        return None
    versions: dict[tuple[int, int], pathlib.Path] = {}
    for path in jetbrains_dir.iterdir():
        match = CONFIG_DIR_PATTERN.fullmatch(path.name)
        if match and path.is_dir():
            versions[(int(match[1]), int(match[2]))] = path
    return versions[max(versions)] if versions else None


def set_option(lines: list[str], prefix: str, value: str) -> list[str]:
    """Replace the existing values of an option, or append the option if there are none.

    :param lines: lines of the vmoptions file
    :param prefix: start of the option, e.g. "-Xmx"
    :param value: new value of the option
    :return: updated lines
    """
    option = f"{prefix}{value}"
    updated: list[str] = []
    done = False
    for line in lines:
        if not line.startswith(prefix):
            updated.append(line)
        elif not done:
            updated.append(option)
            done = True
    if not done:
        updated.append(option)
    return updated


def main(argv: Sequence[str] | None = None) -> int:
    """Update the vmoptions file, and optionally install the desktop entry.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--fix-ssh", action="store_true",
        help="also install a desktop entry that starts PyCharm Professional with access to the SSH agent. "
             "This is an experiment that did not fix the use of TPM keys, as PyCharm has its own SSH implementation.")
    args = parser.parse_args(argv)
    if args.fix_ssh:
        fix_ssh()

    config_home = os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config"
    config_dir = latest_config_dir(pathlib.Path(config_home) / "JetBrains")
    if config_dir is None:
        print("No PyCharm config directory was found.", file=sys.stderr)
        return 1

    heap_mib = heap_size_mib(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    threads = indexer_threads(len(os.sched_getaffinity(0)))

    vmoptions = config_dir / "pycharm64.vmoptions"
    vmoptions.touch()
    # The file may be a symlink, which should not be replaced with a regular file.
    vmoptions = vmoptions.resolve()

    old_content = vmoptions.read_text(encoding="utf-8")
    lines = set_option(old_content.splitlines(), "-Xmx", f"{heap_mib}m")
    lines = set_option(lines, "-Dcaches.indexerThreadsCount=", str(threads))
    summary = [f"-Xmx{heap_mib}m", f"{threads} indexing threads"]
    for prefix, value in host_options(socket.gethostname()):
        lines = set_option(lines, prefix, value)
        summary.append(f"{prefix}{value}")
    new_content = "\n".join(lines) + "\n"

    if new_content == old_content:
        print(f"{vmoptions} is already up to date: {', '.join(summary)}.")
    else:
        write_atomically(vmoptions, new_content)
        print(f"Updated {vmoptions}: {', '.join(summary)}. Restart PyCharm to apply.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
