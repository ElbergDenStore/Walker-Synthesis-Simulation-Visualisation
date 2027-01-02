"""Whose job is next, and about how long the others wait. Plain functions on plain data.

The rule: the next job is the oldest job of the visitor who has waited longest. A visitor waits from the
moment they asked or, if one of their jobs has finished since, from then on. While a job of theirs is running
they are being served, and come after everybody who is not. So visitors take turns, and someone with twenty
jobs holds up a newcomer by at most the job that is running.

Network addresses take turns by the same rule, and the visitors at one address share its turns. So nobody gets
more turns by coming with many cookies. The people behind one address, such as those of an office, share too.
"""

import heapq
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

SIMILAR_WORK_FACTOR = 3.0
"""Jobs of one family are alike if neither has more than this many times the work of the other."""

LATE_FACTOR, LATE_AFTER_s = 1.5, 10.0
"""A running job is late when it has taken this many times the usual time, and so many seconds more."""


@dataclass(frozen=True)
class WaitingRequest:
    """One visitor's wish for one queued job."""

    job: str
    visitor: str
    asked_at: float
    address: str = ""
    """The name of the network address from which it came (addresses.py)."""


@dataclass(frozen=True)
class History:
    """What a visitor, or an address, has had so far."""

    num_running: int = 0
    last_finished_at: float = 0.0


def service_order(
    requests: Sequence[WaitingRequest],
    of_visitors: Mapping[str, History],
    of_addresses: Mapping[str, History],
) -> list[str]:
    """Return the waiting jobs in the order in which they start, if nobody else comes.

    `requests` are in the order in which they were made. The other two say what everybody has had so far. A
    job that several people want is done at the earliest of their turns.
    """
    by_address: dict[str, dict[str, list[WaitingRequest]]] = defaultdict(lambda: defaultdict(list))
    for request in requests:
        by_address[request.address][request.visitor].append(request)
    in_turn = _taking_turns(
        {address: _taking_turns(visitors, of_visitors) for address, visitors in by_address.items()},
        of_addresses,
    )
    return list(dict.fromkeys(request.job for request in in_turn))


def _taking_turns(
    requests_of: Mapping[str, Sequence[WaitingRequest]], histories: Mapping[str, History]
) -> list[WaitingRequest]:
    """Return everybody's first request, then everybody's second, and so on.

    Who has waited longest begins. After their job all others have waited longer, so the order goes round.
    """

    def turn(name: str) -> tuple[int, float]:
        history = histories.get(name, History())
        first_asked_at = min(request.asked_at for request in requests_of[name])
        return history.num_running, max(history.last_finished_at, first_asked_at)

    names = sorted(requests_of, key=turn)
    num_rounds = max(map(len, requests_of.values()), default=0)
    return [
        requests_of[name][number]
        for number in range(num_rounds)
        for name in names
        if number < len(requests_of[name])
    ]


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


def expected_remaining_s(usual_s: float | None, elapsed_s: float) -> float | None:
    """Return how long a running job still takes, or None if nobody can say: none like it has finished, or it
    has already taken much longer than they did."""
    if usual_s is None or elapsed_s > LATE_FACTOR * usual_s + LATE_AFTER_s:
        return None
    return max(usual_s - elapsed_s, 0.0)


def expected_waits_s(
    remaining_s: Sequence[float | None], waiting_s: Sequence[float | None], num_workers: int
) -> list[float | None]:
    """Return for each waiting job how long it takes until it starts.

    `remaining_s` is what is left of each running job, and `waiting_s` how long the waiting jobs take, in
    their order. Each goes to the worker that is free first. After a job of unknown length nothing is known.
    """
    if None in remaining_s:
        return [None] * len(waiting_s)
    num_idle = max(num_workers - len(remaining_s), 0)
    free_after_s = [*remaining_s, *[0.0] * num_idle]
    heapq.heapify(free_after_s)
    starts_s: list[float | None] = []
    for duration_s in waiting_s:
        starts_s.append(free_after_s[0])
        if duration_s is None:
            break
        heapq.heapreplace(free_after_s, free_after_s[0] + duration_s)
    return starts_s + [None] * (len(waiting_s) - len(starts_s))
