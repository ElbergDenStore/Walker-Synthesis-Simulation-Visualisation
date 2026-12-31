"""What the website and its jobs use of the machine, read from /proc by anybody, whoever runs the website."""

import os
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

PROC = Path("/proc")
TICKS_PER_SECOND = os.sysconf("SC_CLK_TCK")
SECONDS_BETWEEN_LOOKS = 1.0


@dataclass(frozen=True)
class ServerUse:
    """What was used between the start and the stop of a `ServerWatch`."""

    duration_s: float
    website_cpu_s: float
    """Processor time of the website itself: pages and the queue."""
    jobs_cpu_s: float
    """Processor time of its jobs."""
    website_memory_GB: float
    """The most memory of its own that the website had at once."""
    memory_GB: float
    """The same for the website and its jobs together."""


class ServerWatch:
    """Watches the process of the website and all that it starts."""

    def __init__(self, website: int) -> None:
        """`website` is the number of the process of `walkersim serve`."""
        self._website, self._most_website, self._most_all = website, 0, 0
        self._is_over = threading.Event()
        self._thread = threading.Thread(target=self._look, daemon=True)

    def start(self) -> None:
        """Begin to count."""
        self._started_at, self._cpu_before_s = time.monotonic(), _cpu_s(self._website)
        self._thread.start()

    def stop(self) -> ServerUse:
        """Return what was used since the start."""
        self._is_over.set()
        self._thread.join()
        website_s, jobs_s = _cpu_s(self._website)
        return ServerUse(
            duration_s=time.monotonic() - self._started_at,
            website_cpu_s=website_s - self._cpu_before_s[0],
            jobs_cpu_s=jobs_s - self._cpu_before_s[1],
            website_memory_GB=self._most_website / 1e9,
            memory_GB=self._most_all / 1e9,
        )

    def _look(self) -> None:
        while not self._is_over.wait(SECONDS_BETWEEN_LOOKS):
            website, jobs = _memory(self._website), sum(map(_memory, _started_by(self._website)))
            self._most_website = max(self._most_website, website)
            self._most_all = max(self._most_all, website + jobs)


def process_of_website() -> int:
    """Return the number of the process of `walkersim serve`. Raises LookupError unless there is one."""
    found = []
    for folder in PROC.glob("[0-9]*"):
        words = _read(folder / "cmdline").split("\0")
        if any(first.endswith("/walkersim") and second == "serve" for first, second in pairwise(words)):
            found.append(int(folder.name))
    if len(found) != 1:
        raise LookupError(f"expected one running `walkersim serve`, found {len(found)}: {sorted(found)}")
    return found[0]


def _cpu_s(website: int) -> tuple[float, float]:
    """Return the processor time so far of the website itself, and of all its jobs, ended ones included."""
    own, of_ended = _times(website)
    return own, of_ended + sum(sum(_times(number)) for number in _started_by(website))


def _times(process: int) -> tuple[float, float]:
    """Return the processor time of a process, and of those that it started and that have ended."""
    values = _stat(process)
    if not values:
        return 0.0, 0.0
    user, system, ended_user, ended_system = (int(value) / TICKS_PER_SECOND for value in values[11:15])
    return user + system, ended_user + ended_system


def _started_by(process: int) -> list[int]:
    """Return the processes that a process started, those that they started, and so on."""
    children = defaultdict(list)
    for folder in PROC.glob("[0-9]*"):
        if values := _stat(int(folder.name)):
            children[int(values[1])].append(int(folder.name))
    found, unseen = [], [process]
    while unseen:
        unseen += (new := children[unseen.pop()])
        found += new
    return found


def _stat(process: int) -> list[str]:
    """Return the values in /proc/<process>/stat from the state on, which is value 3 in proc(5). Before it
    stands the name, which can hold spaces. Empty if the process has ended."""
    return _read(PROC / str(process) / "stat").rpartition(")")[2].split()


def _memory(process: int) -> int:
    """Return the bytes that a process has for itself. Program files, which processes share, do not count."""
    lines = _read(PROC / str(process) / "status").splitlines()
    return sum(int(line.split()[1]) * 1024 for line in lines if line.startswith(("RssAnon:", "RssShmem:")))


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:  # it has ended meanwhile
        return ""
