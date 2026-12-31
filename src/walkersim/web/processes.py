"""One command as a process of the operating system: its limits, its memory, and how it is stopped.

A command can start processes of its own. All of them are in one process group, whose number is that of the
first, so they are measured and stopped together.
"""

import os
import resource
import signal
import subprocess
from pathlib import Path

from walkersim.web.settings import GIGABYTE, ServerSettings

SECONDS_TO_STOP = 5.0
PROCESS_NUMBER = "process.txt"
"""The file in the folder of a job that holds the number of its process while it runs."""
FIRST_TO_GO = "1000"
"""If the machine runs out of memory, Linux ends the process with the highest number: a job, not the
website."""
SHARED_FAIRLY = "Pss:"
"""The line of `smaps_rollup` with the memory of a process, of which it counts its share where several use the
same."""


def environment(num_threads: int) -> dict[str, str]:
    """Return the environment of a command: the server's, with the number of threads for every library."""
    threads = {name: str(num_threads) for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
    return os.environ | threads | {"PYTHONUNBUFFERED": "1"}


def limit(process: subprocess.Popen, settings: ServerSettings) -> None:
    """Lower the priority of a process that has just started, and limit its memory and files.

    What it starts inherits this. The limit on memory holds for each process alone; the worker measures all
    of them together (`memory_of_group`).
    """
    try:
        os.setpriority(os.PRIO_PROCESS, process.pid, settings.niceness)
        if hasattr(resource, "prlimit"):  # Linux
            memory, file_size = int(settings.max_memory_GB * GIGABYTE), int(settings.max_file_GB * GIGABYTE)
            resource.prlimit(process.pid, resource.RLIMIT_DATA, (memory, memory))
            resource.prlimit(process.pid, resource.RLIMIT_FSIZE, (file_size, file_size))
            Path(f"/proc/{process.pid}/oom_score_adj").write_text(FIRST_TO_GO, encoding="ascii")
    except (ProcessLookupError, FileNotFoundError):  # it has ended already
        pass


def memory_of_group(number: int) -> int:
    """Return the bytes of memory that all processes of a group use together; 0 where there is no /proc."""
    return sum(_memory_of(folder) for folder in Path("/proc").glob("[0-9]*") if _group_of(folder) == number)


def _group_of(process_folder: Path) -> int | None:
    try:
        return os.getpgid(int(process_folder.name))
    except ProcessLookupError:
        return None


def _memory_of(process_folder: Path) -> int:
    try:
        lines = (process_folder / "smaps_rollup").read_text(encoding="ascii").splitlines()
    except OSError:  # it has ended meanwhile
        return 0
    return sum(int(line.split()[1]) * 1024 for line in lines if line.startswith(SHARED_FAIRLY))


def stop_process(process: subprocess.Popen) -> None:
    """Stop a process and all that it started: first with a request, then by force."""
    if process.poll() is not None:
        return
    _signal_group(process.pid, signal.SIGTERM)
    try:
        process.wait(SECONDS_TO_STOP)
    except subprocess.TimeoutExpired:
        _signal_group(process.pid, signal.SIGKILL)
        process.wait()


def stop_left_over_process(folder: Path) -> None:
    """Stop the process that a server which was killed left behind, so that no two write into one folder.

    Its number may belong to another program by now. It is ours only if it works in the folder of the job.
    """
    try:
        number = int((folder / PROCESS_NUMBER).read_text(encoding="utf-8"))
        is_ours = Path(f"/proc/{number}/cwd").resolve() == folder.resolve()
    except (OSError, ValueError):
        return
    if is_ours:
        _signal_group(number, signal.SIGKILL)


def _signal_group(number: int, which: signal.Signals) -> None:
    try:
        os.killpg(number, which)
    except ProcessLookupError:
        pass
