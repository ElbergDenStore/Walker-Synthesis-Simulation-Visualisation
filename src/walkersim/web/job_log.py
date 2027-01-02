"""The log of the server: one line for each job that is over, with the times that matter.

    2026-12-31 11:41:52 job 3fT0... done: search delta exact, asked 11:41:30, waited 2 s, ran 20 s

It names the folder of the job, in which errors.txt says more, and neither the visitor nor their address.
"""

import logging
import time

from walkersim.web.job_types import Job

logger = logging.getLogger(__name__)


def show_log() -> None:
    """Print what the website logs, for the terminal or the journal of the system."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    package = logging.getLogger("walkersim")
    package.addHandler(handler)
    package.setLevel(logging.INFO)


def log_if_over(job: Job | None) -> None:
    """Write the line of a job that has ended. One that will be run again after a restart has none yet."""
    if job is None or not job.is_over:
        return
    asked_at = time.strftime("%H:%M:%S", time.localtime(job.created_at))
    logger.info(
        f"job {job.id} {job.state}: {job.request.family}, asked {asked_at}, "
        f"waited {job.started_at - job.created_at:.0f} s, ran {job.finished_at - job.started_at:.0f} s"
    )
