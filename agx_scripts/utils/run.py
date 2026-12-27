"""Utilities for running external commands.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from collections.abc import Callable, Sequence
import logging
import os
import shutil
import subprocess as sp
import sys
import threading
import typing as tp

from agx_scripts.utils.misc import apply_backspaces

logger: logging.Logger = logging.getLogger(__name__)


def _stream_output(
        command: Sequence[str],
        handle_chunk: Callable[[bytes], object],
        cwd: str | os.PathLike[str] | None = None,
        sudo: bool = False) -> int:
    """Run a command and forward its stdout and stderr to the terminal as they arrive instead of line by line.

    :param command: command and its arguments
    :param handle_chunk: function that is called with each chunk of the output
    :param cwd: working directory for the command
    :param sudo: run the command as sudo if not already root
    :return: return code of the command
    :raises RuntimeError: if the output of the process could not be captured
    """
    command = list(command)
    if sudo and os.geteuid() != 0:
        command = ["sudo", *command]
    logger.info("Running %s", command)
    sys.stdout.flush()
    with sp.Popen(command, cwd=cwd, stdout=sp.PIPE, stderr=sp.STDOUT) as process:
        if process.stdout is None:
            raise RuntimeError("Failed to capture the output of the process.")
        while chunk := os.read(process.stdout.fileno(), 65536):
            handle_chunk(chunk)
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
    return process.returncode


@tp.overload
def run(
        command: list[str],
        *,
        check: bool = True,
        get_output: tp.Literal[False] = False,
        print_output: bool = True,
        stderr: bool = True,
        sudo: bool = False) -> int: ...


@tp.overload
def run(
        command: list[str],
        *,
        check: bool = True,
        get_output: tp.Literal[True],
        print_output: bool = True,
        stderr: bool = True,
        sudo: bool = False) -> tuple[int, list[str]]: ...


def run(  # noqa: PLR0913
        command: list[str],
        *,
        check: bool = True,
        get_output: bool = False,
        print_output: bool = True,
        stderr: bool = True,
        sudo: bool = False) -> int | tuple[int, list[str]]:
    """Run an external command as a subprocess.

    :param command: command and its arguments
    :param check: whether to check the return code and raise an error accordingly
    :param get_output: whether to extract output to Python
    :param print_output: print command output to console
    :param stderr: whether to capture stderr output as well
    :param sudo: run the command as sudo if not already root
    :return: return code of the command, and the output lines if get_output is True
    :raises CalledProcessError: if check is True and the command fails
    """
    logger.info("Running %s", command)
    if sudo and os.geteuid() != 0:
        command = ["sudo", *command]
    # Setting bufsize=1 would result in
    # RuntimeWarning: line buffering (buffering=1) isn't supported in binary mode, the default buffer size will be used
    process = sp.Popen(command, stdout=sp.PIPE, stderr=sp.PIPE if stderr else None)
    if process.stdout is None:
        raise RuntimeError("Failed to capture the output of the process.")
    output: list[str] = []
    lock = threading.Lock()

    def handle_stream(stream: tp.IO[bytes], is_stderr: bool) -> None:
        with stream:
            for raw_line in stream:
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if not line:
                    continue
                with lock:
                    if is_stderr:
                        logger.error(line)
                    else:
                        logger.info(line)
                    if get_output:
                        output.append(line)
                    if print_output:
                        print(line)

    # The streams have to be read concurrently.
    # Otherwise the process could block on writing to a full pipe, while this process waits for the other pipe.
    stderr_thread: threading.Thread | None = None
    if process.stderr is not None:
        stderr_thread = threading.Thread(target=handle_stream, args=(process.stderr, True), daemon=True)
        stderr_thread.start()
    handle_stream(process.stdout, is_stderr=False)
    if stderr_thread is not None:
        stderr_thread.join()
    return_code = process.wait()
    if check and return_code:
        raise sp.CalledProcessError(return_code, command)
    if get_output:
        return return_code, output
    return return_code


def run_cmd(command: list[str], timeout: float = 15) -> str | None:
    """Run a command and get its output.

    :param command: command and its arguments
    :param timeout: timeout in seconds
    :return: stdout, or None if the command is not available or fails
    """
    if shutil.which(command[0]) is None:
        logger.debug("Command not found: %s", command[0])
        return None
    try:
        result = sp.run(
            command, capture_output=True, text=True, timeout=timeout, check=False,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, sp.SubprocessError) as e:
        logger.debug("Running %s failed: %s", command, e)
        return None
    if result.returncode != 0:
        logger.debug("%s returned %d: %s", command, result.returncode, result.stderr.strip())
        return None
    return result.stdout


def run_interactive(command: Sequence[str], check: bool = True, sudo: bool = False) -> int:
    """Run a command so that it uses the terminal directly.

    The output is not logged, but the command can prompt the user, and its output is shown without delays.

    :param command: command and its arguments
    :param check: whether to check the return code and raise an error accordingly
    :param sudo: run the command as sudo if not already root
    :return: return code of the command
    :raises CalledProcessError: if check is True and the command fails
    """
    command = list(command)
    if sudo and os.geteuid() != 0:
        command = ["sudo", *command]
    logger.info("Running interactively %s", command)
    return_code = sp.run(command, check=check).returncode
    logger.info("Return code: %s", return_code)
    return return_code


def run_live(command: Sequence[str], check: bool = False, sudo: bool = False) -> int:
    """Run a command so that its output is shown live, including progress indicators, and also logged.

    Lines are logged once they are complete, without the intermediate states of the progress indicators.

    :param command: command and its arguments
    :param check: whether to check the return code and raise an error accordingly
    :param sudo: run the command as sudo if not already root
    :return: return code of the command
    :raises CalledProcessError: if check is True and the command fails
    """
    pending = b""

    def log_line(line: bytes) -> None:
        text = apply_backspaces(line.decode("utf-8", errors="replace")).rstrip()
        if text:
            logger.info(text)

    def handle_chunk(chunk: bytes) -> None:
        nonlocal pending
        *lines, pending = (pending + chunk).split(b"\n")
        for line in lines:
            log_line(line)

    return_code = _stream_output(command, handle_chunk, sudo=sudo)
    log_line(pending)
    logger.info("Return code: %s", return_code)
    if check and return_code:
        raise sp.CalledProcessError(return_code, command)
    return return_code


def run_tee(
        command: Sequence[str],
        path: str | os.PathLike[str],
        *,
        cwd: str | os.PathLike[str] | None = None,
        sudo: bool = False) -> int:
    """Run a command so that its output is both shown on the terminal and saved to a file.

    The output is forwarded as it arrives instead of line by line, so that prompts are visible,
    and the command can read the answers from the terminal.

    :param command: command and its arguments
    :param path: file to save the stdout and stderr of the command to
    :param cwd: working directory for the command
    :param sudo: run the command as sudo if not already root
    :return: return code of the command
    """
    with open(path, "wb") as file:
        return_code = _stream_output(command, file.write, cwd=cwd, sudo=sudo)
    logger.info("Return code: %s", return_code)
    return return_code


def run_to_file(command: Sequence[str], file: tp.BinaryIO, stderr: bool = True) -> int:
    """Run a command and write its output to a file.

    Unlike with :func:`run_cmd`, there is no timeout, the locale is not changed,
    and the output is saved even if the command fails.

    :param command: command and its arguments
    :param file: file opened in the binary mode
    :param stderr: whether to write also stderr to the file instead of the terminal
    :return: return code of the command, or 127 if it could not be started
    """
    # The command writes directly to the file descriptor.
    file.flush()
    try:
        return sp.run(command, stdout=file, stderr=sp.STDOUT if stderr else None, check=False).returncode
    except OSError as e:
        logger.warning("Running %s failed: %s", command, e)
        return 127


def tool_exists(name: str) -> bool:
    """Check whether a tool is available, and tell the user if it's not.

    :param name: name of the tool
    :return: whether the tool is in PATH
    """
    if shutil.which(name) is None:
        print(f'The command "{name}" was not found.')
        return False
    return True
