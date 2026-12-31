"""The page /health: whether the website does its work, for a program that asks every minute or so.

    {"is_well": true, "problems": [], "num_running": 3, "num_waiting": 12, "oldest_waiting_s": 85}

It answers 200 if all is well and 503 if not, because most such programs look at nothing else. It is as public
as the other pages, so it says no more than the queue does: nothing about anybody's jobs or about the machine.
A long queue is no problem, it is what the page of a job tells people about.
"""

import time
from dataclasses import dataclass

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response

from walkersim.web.page_setup import TheService
from walkersim.web.queue_state import QueueState

router = APIRouter(include_in_schema=False)

GRACE_s = 60.0
"""A job may take this much longer to start or to stop than it should."""


@dataclass(frozen=True)
class Workforce:
    """Who runs the jobs."""

    num_expected: int
    num_working: int
    max_job_s: float
    """The time after which a job is stopped."""
    since_look_s: float
    """How long ago one of them last looked for a job."""


@router.api_route("/health", methods=["GET", "HEAD"])
def health(service: TheService) -> Response:
    """Say whether the queue moves and there is room for results."""
    queue, now = service.queue.now(), service.store.clock()
    settings = service.settings
    workforce = Workforce(
        num_expected=settings.num_workers,
        num_working=service.workers.num_working,
        max_job_s=settings.max_minutes * 60,
        since_look_s=time.monotonic() - service.workers.last_look_at,
    )
    problems = problems_of_queue(queue, now, workforce)
    if not service.storage.can_make_room():
        problems.append("There is no room on the disk for new results.")
    answer = {
        "is_well": not problems,
        "problems": problems,
        "num_running": len(queue.running),
        "num_waiting": len(queue.waiting),
        "oldest_waiting_s": round(max((now - job.created_at for job in queue.waiting), default=0)),
    }
    return JSONResponse(answer, 503 if problems else 200)


def problems_of_queue(queue: QueueState, now: float, workforce: Workforce) -> list[str]:
    """Return what is wrong with the queue at the time `now`, in sentences."""
    problems = []
    if workforce.num_working < workforce.num_expected:
        problems.append("A worker has stopped. Restart the website.")
    if any(now - job.started_at > workforce.max_job_s + GRACE_s for job in queue.running):
        problems.append("A job runs longer than it may, and was not stopped.")
    # Whoever has no job looks for one several times a second, unless the file of the queue cannot be written.
    if len(queue.running) < workforce.num_expected and workforce.since_look_s > GRACE_s:
        problems.append("Not all workers are busy, and none of them can take a job.")
    return problems
