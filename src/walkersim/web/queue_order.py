"""Whose job is next, and about how long the others wait. Plain functions on plain data.

The rule: the next job is the oldest job of the visitor who has waited longest. A visitor waits from the moment
they asked or, if one of their jobs has finished since, from then on. While a job of theirs is running they are
being served, and come after everybody who is not. So visitors take turns, and someone with twenty jobs holds
up a newcomer by at most the job that is running.
"""

import heapq
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

SIMILAR_WORK_FACTOR = 3.0
"""Jobs of one family are alike if neither has more than this many times the work of the other."""


@dataclass(frozen=True)
class WaitingRequest:
    """One visitor's wish for one queued job."""

    job: str
    visitor: str
    asked_at: float


@dataclass(frozen=True)
class VisitorHistory:
    """What this visitor has had so far."""

    num_running: int = 0
    last_finished_at: float = 0.0


def service_order(
    requests: Sequence[WaitingRequest], histories: Mapping[str, VisitorHistory]
) -> list[str]:
    """Return the waiting jobs in the order in which they start, if nobody else comes.

    `requests` are in the order in which they were made. After a visitor's job, all others who wait have
    waited longer, so the order goes round: everybody's first job, everybody's second, and so on. A job that
    several people want is done at the earliest of their turns.
    """
    jobs_of: dict[str, list[WaitingRequest]] = {}
    for request in requests:
        jobs_of.setdefault(request.visitor, []).append(request)

    def turn(visitor: str) -> tuple[int, float]:
        history = histories.get(visitor, VisitorHistory())
        return history.num_running, max(history.last_finished_at, jobs_of[visitor][0].asked_at)

    visitors = sorted(jobs_of, key=turn)
    num_rounds = max(map(len, jobs_of.values()), default=0)
    in_turn = [
        jobs_of[visitor][number].job
        for number in range(num_rounds)
        for visitor in visitors
        if number < len(jobs_of[visitor])
    ]
    return list(dict.fromkeys(in_turn))


@dataclass(frozen=True)
class FinishedJob:
    """How long a job took."""

    family: str
    work: float
    duration_s: float


def expected_duration_s(family: str, work: float, finished: Sequence[FinishedJob]) -> float | None:
    """Return the median time of finished jobs like this one, or None if there has been none."""
    alike = [
        job.duration_s
        for job in finished
        if job.family == family
        and job.work <= work * SIMILAR_WORK_FACTOR
        and work <= job.work * SIMILAR_WORK_FACTOR
    ]
    return median(alike) if alike else None


def expected_wait_s(remaining_s: Sequence[float], ahead_s: Sequence[float], num_workers: int) -> float:
    """Return how long it takes until a worker is free for the next job.

    `remaining_s` is what is left of each running job, and `ahead_s` how long the jobs ahead take, in their
    order. Each job goes to the worker that is free first.
    """
    num_idle = max(num_workers - len(remaining_s), 0)
    free_after_s = [*remaining_s, *[0.0] * num_idle]
    heapq.heapify(free_after_s)
    for duration_s in ahead_s:
        heapq.heappush(free_after_s, heapq.heappop(free_after_s) + duration_s)
    return free_after_s[0]
