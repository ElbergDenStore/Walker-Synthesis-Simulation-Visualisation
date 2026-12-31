"""Take the times: check a case first, then repeat it, and say how far the numbers can be trusted.

What disturbs a time on a shared machine is other programs. They slow a run down even if a processor is free
for it (measured: by a third, docs/performance.md). So each repeat waits for a quiet moment while patience
lasts, and records how many processors others used during it. Two checkouts that are compared are measured in
turns, so that whatever cannot be avoided hits both.
"""

import math
import statistics
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from tools.benchmarking.cases import Case
from tools.benchmarking.machine import QUIET_CPUS, wait_until_quiet
from tools.benchmarking.worker import Worker

MIN_REPEAT_s = 0.2
"""A repeat calls a quick case so often that it takes at least this long. The load of the machine cannot be
told in less."""

MIN_QUIET_REPEATS = 3
"""With at least this many quiet repeats the others are ignored."""

LARGEST_SPREAD = 0.1
"""Beyond this spread a time is called unsteady."""


@dataclass
class Timing:
    """The times of one case with one number of threads."""

    case: str
    num_threads: int
    problems: list[str] = field(default_factory=list)
    """Where the result is wrong. Then the times mean nothing, and the table does not show them."""
    seconds: list[float] = field(default_factory=list)
    """Time of one call, `[repeat]`."""
    other_cpus: list[float] = field(default_factory=list)
    """How many processors other programs used meanwhile, `[repeat]`."""

    @property
    def num_quiet(self) -> int:
        """In how many repeats the machine was quiet."""
        return sum(cpus <= QUIET_CPUS for cpus in self.other_cpus)

    @property
    def used_seconds(self) -> list[float]:
        """The quiet repeats, or all of them if too few were quiet."""
        if self.num_quiet < MIN_QUIET_REPEATS:
            return self.seconds
        return [s for s, cpus in zip(self.seconds, self.other_cpus, strict=True) if cpus <= QUIET_CPUS]

    @property
    def best_s(self) -> float:
        """The score: other programs can only make a run slower, so the fastest one was disturbed least."""
        return min(self.used_seconds)

    @property
    def median_s(self) -> float:
        """The middle one of the repeats."""
        return statistics.median(self.used_seconds)

    @property
    def spread(self) -> float:
        """How much slower the median is than the best, as a fraction."""
        return self.median_s / self.best_s - 1

    @property
    def verdict(self) -> str:
        """Whether the time can be trusted, in a word or two."""
        if self.problems:
            return "WRONG RESULT"
        if self.num_quiet < MIN_QUIET_REPEATS:
            return "machine busy"
        return "unsteady" if self.spread > LARGEST_SPREAD else "ok"


class Patience:
    """The time that all repeats of a run together may spend waiting for a quiet machine."""

    def __init__(self, seconds: float) -> None:
        self.left_s = seconds

    def wait_until_quiet(self) -> None:
        """Wait for a quiet machine, or not at all if the patience is used up."""
        if self.left_s <= 0:
            return
        self.left_s -= wait_until_quiet(self.left_s)
        if self.left_s <= 0:
            print("the machine does not become quiet; measuring anyway", file=sys.stderr, flush=True)


def measure(
    workers: Sequence[Worker], case: Case, num_threads: int, num_repeats: int, patience: Patience
) -> list[Timing]:
    """Return one `Timing` per worker. A worker whose result is wrong is not timed any further."""
    timings = [Timing(case.name, num_threads) for _ in workers]
    num_calls = 1
    for worker, timing in zip(workers, timings, strict=True):
        # The first call also fills caches. The second one says how many calls make a repeat.
        for _ in range(2):
            first = worker.ask(case=case.name, num_threads=num_threads)
            timing.problems = timing.problems or first["problems"]
        num_calls = max(num_calls, math.ceil(MIN_REPEAT_s / first["seconds_per_call"]))

    for _ in range(num_repeats):
        for worker, timing in zip(workers, timings, strict=True):
            if timing.problems:
                continue
            patience.wait_until_quiet()
            repeat: dict[str, Any] = worker.ask(case=case.name, num_threads=num_threads, num_calls=num_calls)
            timing.problems = repeat["problems"]
            timing.seconds.append(repeat["seconds_per_call"])
            timing.other_cpus.append(repeat["other_cpus"])
    return timings
