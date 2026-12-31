"""What a visitor can do, whether from a page or from a script: ask for a job, look at it, cancel it.

The pages (app.py) and the JSON interface (api.py) call these functions and add nothing of their own.
"""

import math
import shutil
from dataclasses import dataclass
from pathlib import Path

from walkersim.config import SynthesisConfig
from walkersim.provenance import git_state, package_versions
from walkersim.web import job_folder
from walkersim.web.configuration_text import as_text
from walkersim.web.form import Answers, configurations_of
from walkersim.web.job_types import DesignChoice, Job, JobRequest
from walkersim.web.jobs import JobStore
from walkersim.web.limits import Refusal, TooBusy, check_configuration
from walkersim.web.queue_order import FinishedJob, expected_duration_s, expected_wait_s
from walkersim.web.settings import ServerSettings
from walkersim.web.wording import configuration_of
from walkersim.web.worker import GIGABYTE, Workers


@dataclass(frozen=True)
class Outlook:
    """What can be said about a queued job."""

    num_ahead: int
    """Jobs that start before it, if nobody else comes, and those that are running."""
    wait_s: float | None
    """About how long until it starts. None if a job ahead is of a kind that has never finished here."""


class Service:
    """The website without its pages: the settings, the jobs and their folders."""

    def __init__(self, data_folder: Path, settings: ServerSettings) -> None:
        self.settings = settings
        self.jobs_folder = data_folder / "jobs"
        self.jobs_folder.mkdir(parents=True, exist_ok=True)
        self.store = JobStore(
            data_folder / "jobs.sqlite",
            program=git_state()["commit"] or package_versions()["walkersim"],
            max_waiting=settings.max_waiting,
            max_waiting_per_visitor=settings.max_waiting_per_visitor,
        )
        self.workers = Workers(self.store, self.jobs_folder, settings)

    def folder_of(self, job: Job) -> Path:
        """Return the folder of a job. Its name was made by the server, not by a visitor."""
        return self.jobs_folder / job.id

    def ask_with_answers(self, answers: Answers, visitor: str) -> list[Job]:
        """Queue the search, or the two searches, that the first page describes."""
        texts = [as_text(config) for config in configurations_of(answers)]
        for text in texts:  # both are checked before the first is queued
            check_configuration(text, self.settings)
        return [self.ask_with_text(text, visitor, answers.place or None) for text in texts]

    def ask_with_text(self, text: str, visitor: str, place: str | None = None) -> Job:
        """Queue the search or the simulation that a configuration describes."""
        checked = check_configuration(text, self.settings)
        self._check_disk()
        config = checked.config
        if isinstance(config, SynthesisConfig):
            kind, family = "search", f"search {config.kind} {config.verification}"
        else:
            kind, family = "simulation", f"simulation {'with' if config.link else 'without'} link"
        request = JobRequest(kind, checked.text, checked.work, family, place)
        return self.store.ask(request, visitor)

    def ask_simulation(self, search: Job, orbit_height_km: float, visitor: str) -> Job:
        """Queue a day with the design that a search found at one orbit height."""
        for design in job_folder.stated_designs(self.folder_of(search)):
            if design.orbit_height_km == orbit_height_km:
                path = self.folder_of(search) / f"result/designs/{design.orbit_height_km:g}km.toml"
                return self.ask_with_text(path.read_text(encoding="utf-8"), visitor, search.request.place)
        raise Refusal("This search has no design at that height.")

    def ask_explanation(self, search: Job, design: DesignChoice, visitor: str) -> Job:
        """Queue the question why a design does not cover the region of a search."""
        numbers = [value for value in vars(design).values() if value is not None]
        if search.request.kind != "search" or not all(map(math.isfinite, numbers)):
            raise Refusal("Give the design of a search in numbers.")
        config = configuration_of(search.request.configuration)
        if design.orbit_height_km not in config.orbit_height_values_km():
            raise Refusal(f"The search has no orbit height of {design.orbit_height_km:g} km.")
        for name, (fewest, most) in {
            "num_planes": config.num_planes_range,
            "sats_per_plane": config.sats_per_plane_range,
        }.items():
            if not fewest <= getattr(design, name) <= most:
                raise Refusal(f"{name} was searched from {fewest} to {most} only.")
        self._check_disk()
        request = JobRequest(
            "explanation",
            search.request.configuration,
            family=f"explanation {config.verification}",
            place=search.request.place,
            design=design,
        )
        return self.store.ask(request, visitor)

    def outlook(self, job: Job) -> Outlook:
        """Return the place of a queued job and about how long it waits."""
        finished = self._finished()
        running = self.store.running()
        waiting = [other.id for other in self.store.waiting()]
        ahead = [self.store.get(job_id) for job_id in waiting[: _position(waiting, job.id)]]
        durations_s = [self._duration_s(other, finished) for other in [*running, *ahead] if other]
        if None in durations_s:
            return Outlook(len(durations_s), None)
        now = self.store.clock()
        remaining_s = [
            max(duration_s - (now - (other.started_at or now)), 0.0)
            for other, duration_s in zip(running, durations_s, strict=False)
        ]
        wait_s = expected_wait_s(remaining_s, durations_s[len(running) :], self.settings.num_workers)
        return Outlook(len(durations_s), wait_s)

    def usual_duration_s(self, job: Job) -> float | None:
        """Return how long finished jobs like this one took, or None if there are none."""
        return self._duration_s(job, self._finished())

    def _finished(self) -> list[FinishedJob]:
        return [
            FinishedJob(job.request.family, job.request.work, job.finished_at - job.started_at)
            for job in self.store.finished()
        ]

    def _duration_s(self, job: Job, finished: list[FinishedJob]) -> float | None:
        return expected_duration_s(job.request.family, job.request.work, finished)

    def _check_disk(self) -> None:
        if shutil.disk_usage(self.jobs_folder).free < self.settings.min_free_disk_GB * GIGABYTE:
            raise TooBusy("This server has no room for new results at the moment. Please try again later.")


def _position(waiting: list[str], job_id: str) -> int:
    """Return the place in the queue. A job that has started meanwhile has nobody ahead."""
    return waiting.index(job_id) if job_id in waiting else 0
