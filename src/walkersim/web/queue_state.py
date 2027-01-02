"""What everybody who waits wants to know: how many jobs are ahead, and about how long that takes.

It is worked out for the whole queue at once and kept for a second. So it costs the same whether one page asks
or a thousand, and all numbers on a page are from the same moment.
"""

import threading
import time
from dataclasses import dataclass

from walkersim.web.job_types import Job
from walkersim.web.jobs import JobStore
from walkersim.web.queue_order import (
    FinishedJob,
    expected_duration_s,
    expected_remaining_s,
    expected_waits_s,
)

SECONDS_KEPT = 1.0
SOONEST_LOOK_S, LATEST_LOOK_S = 1, 30


@dataclass(frozen=True)
class Outlook:
    """What can be said about a queued job."""

    num_ahead: int
    """Jobs that start before it, if nobody else comes, and those that are running."""
    wait_s: float | None
    """About how long until it starts. None if nobody can say: a job ahead is of a kind that has never
    finished here, or takes much longer than usual."""


NEXT = Outlook(0, 0.0)


@dataclass(frozen=True)
class QueueState:
    """The queue at one moment."""

    running: list[Job]
    waiting: list[Job]
    """In the order in which they will start, if nobody else comes."""
    outlooks: dict[str, Outlook]
    """Of the waiting jobs, by their names."""
    finished: list[FinishedJob]

    def outlook(self, job: Job) -> Outlook:
        """Return the outlook of a queued job. One that has started since it was read has nobody ahead."""
        return self.outlooks.get(job.id, NEXT)

    def usual_duration_s(self, job: Job) -> float | None:
        """Return how long finished jobs like this one took, or None if there are none."""
        return expected_duration_s(job.request.family, job.request.work, self.finished)


class QueueWatch:
    """Gives the state of the queue to everybody who looks, and works it out once a second at most."""

    def __init__(self, store: JobStore, num_workers: int) -> None:
        self._store, self._num_workers = store, num_workers
        self._state: QueueState | None = None
        self._worked_out_at = 0.0
        self._lock = threading.Lock()

    def now(self) -> QueueState:
        """Return the state of the queue, at most `SECONDS_KEPT` old."""
        with self._lock:  # who comes while it is being worked out waits for the result
            if self._state is None or time.monotonic() - self._worked_out_at > SECONDS_KEPT:
                self._state = _state_of(self._store, self._num_workers)
                self._worked_out_at = time.monotonic()
            return self._state

    def has_changed(self) -> None:
        """Call when a job was added or cancelled, so that the visitor sees it at once."""
        with self._lock:
            self._state = None


def _state_of(store: JobStore, num_workers: int) -> QueueState:
    jobs, now = store.now(), store.clock()
    finished = [
        FinishedJob(job.request.family, job.request.work, job.finished_at - job.started_at)
        for job in jobs.finished
    ]

    def usual_s(job: Job) -> float | None:
        return expected_duration_s(job.request.family, job.request.work, finished)

    def remaining_s(job: Job) -> float | None:
        return expected_remaining_s(usual_s(job), now - job.started_at)

    waits_s = expected_waits_s(
        [remaining_s(job) for job in jobs.running], [usual_s(job) for job in jobs.waiting], num_workers
    )
    outlooks = {
        job.id: Outlook(len(jobs.running) + place, wait_s)
        for place, (job, wait_s) in enumerate(zip(jobs.waiting, waits_s, strict=True))
    }
    return QueueState(jobs.running, jobs.waiting, outlooks, finished)


def next_look_s(expected_s: float | None) -> int:
    """Return after how many seconds an open page looks again: a tenth of the time that it still waits, or has
    been running, within limits. Without an estimate, in the middle."""
    if expected_s is None:
        return 10
    return round(min(max(expected_s / 10, SOONEST_LOOK_S), LATEST_LOOK_S))
