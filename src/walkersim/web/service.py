"""What a visitor can do, whether from a page or from a script: ask for a job, look at it, cancel it.

The pages (start_page.py, job_pages.py) and the JSON interface (api.py) call these functions and add
nothing of their own.
"""

from dataclasses import replace
from pathlib import Path

from walkersim.config import SynthesisConfig
from walkersim.plotting.stated_search import smallest_of
from walkersim.provenance import git_state, package_versions
from walkersim.web import job_folder
from walkersim.web.addresses import AddressNames
from walkersim.web.configuration_text import as_text, configuration_of
from walkersim.web.form import Answers, configurations_of
from walkersim.web.job_types import DesignChoice, Job, JobRequest, Visitor
from walkersim.web.jobs import JobStore, QueueLimits
from walkersim.web.limits import (
    WORDS_OF_THE_FORM,
    Refusal,
    TooBusy,
    check_configuration,
    checked_number,
)
from walkersim.web.queue_state import QueueWatch
from walkersim.web.settings import ServerSettings
from walkersim.web.storage import Storage
from walkersim.web.worker import Workers


class Service:
    """The website without its pages: the settings, the jobs and their folders."""

    def __init__(self, data_folder: Path, settings: ServerSettings) -> None:
        self.settings = settings
        jobs_folder = data_folder / "jobs"
        jobs_folder.mkdir(parents=True, exist_ok=True)
        self.store = JobStore(
            data_folder / "jobs.sqlite",
            program=git_state()["commit"] or package_versions()["walkersim"],
            limits=QueueLimits(
                settings.max_waiting,
                settings.max_waiting_per_visitor,
                settings.max_waiting_per_address,
                settings.max_requests_per_address_per_hour,
            ),
        )
        self.storage = Storage(self.store, jobs_folder, settings)
        self.workers = Workers(self.store, self.storage, settings)
        self.queue = QueueWatch(self.store, settings.num_workers)
        self.address_names = AddressNames()

    def folder_of(self, job: Job) -> Path:
        """Return the folder of a job. Its name was made by the server, not by a visitor."""
        return self.storage.folder_of(job.id)

    def ask_with_answers(self, answers: Answers, visitor: Visitor) -> Job:
        """Queue the search that the first page describes. For both arrangements of the rings it is one job
        with two searches, because the visitor asked one question and gets one answer."""
        first, *others = [
            check_configuration(as_text(config), self.settings, WORDS_OF_THE_FORM)
            for config in configurations_of(answers)
        ]
        request = JobRequest(
            "search",
            first.text,
            work=sum(checked.work for checked in (first, *others)),
            family=f"search {answers.arrangement} {first.config.verification}",
            place=answers.place or None,
            second_configuration=others[0].text if others else None,
        )
        return self._queue(request, visitor)

    def ask_with_text(self, text: str, visitor: Visitor, place: str | None = None) -> Job:
        """Queue the search or the simulation that a configuration describes."""
        checked = check_configuration(text, self.settings)
        config = checked.config
        if isinstance(config, SynthesisConfig):
            kind, family = "search", f"search {config.kind} {config.verification}"
        else:
            kind, family = "simulation", f"simulation {'with' if config.link else 'without'} link"
        request = JobRequest(kind, checked.text, work=checked.work, family=family, place=place)
        return self._queue(request, visitor)

    def ask_simulation(self, search: Job, orbit_height_km: float, visitor: Visitor) -> Job:
        """Queue a day with the smallest design that a search found at one orbit height."""
        folder = self.folder_of(search)
        designs = job_folder.stated_designs(folder)
        design = smallest_of(one for one in designs if one.orbit_height_km == orbit_height_km)
        if design is None:
            raise Refusal("The search has not finished, or it has no design at that height.")
        path = job_folder.configuration_of_design(folder, design)
        return self.ask_with_text(path.read_text(encoding="utf-8"), visitor, search.request.place)

    def ask_nearest_miss(self, search: Job, visitor: Visitor) -> Job:
        """Queue the question why fewer satellites than a search found are not enough."""
        smallest = smallest_of(job_folder.stated_designs(self.folder_of(search)))
        if smallest is None:
            raise Refusal("The search has not finished, or it has found no design.")
        if configuration_of(search.request.configuration).verification != "exact":
            raise Refusal('This is known only for a search with verification = "exact".')
        request = JobRequest(
            "nearest_miss",
            search.request.configuration,
            work=search.request.work,
            family="nearest miss",
            place=search.request.place,
            design=job_folder.as_choice(smallest),
            second_configuration=search.request.second_configuration,
        )
        return self._queue(request, visitor)

    def ask_explanation(self, search: Job, design: DesignChoice, visitor: Visitor) -> Job:
        """Queue the question why a design does not cover the region of a search."""
        if search.request.kind != "search":
            raise Refusal("Only the designs of a search can be explained.")
        text = configuration_of_kind(search, "star" if design.phasing is None else "delta")
        config = configuration_of(text)
        if design.orbit_height_km not in config.orbit_height_values_km():
            raise Refusal(f"The search has no orbit height of {design.orbit_height_km:g} km.")
        checked_number(design.num_planes, "num_planes", *config.num_planes_range, is_whole=True)
        checked_number(design.sats_per_plane, "sats_per_plane", *config.sats_per_plane_range, is_whole=True)
        checked_number(design.inclination_deg, "inclination_deg", 0, 180)
        if design.phasing is not None:
            checked_number(design.phasing, "phasing", 0, design.num_planes - 1)
        request = JobRequest(
            "explanation",
            text,
            family=f"explanation {config.verification}",
            place=search.request.place,
            design=design,
        )
        return self._queue(request, visitor)

    def cancel(self, job: Job, visitor: Visitor) -> Job:
        """Take back a visitor's request, and return what became of the job."""
        self.store.withdraw(job.id, visitor.cookie)
        self.queue.has_changed()
        now = self.store.get(job.id)
        if now is None:  # it waited and nobody else wanted it; before a restart it may have run for a while
            self.storage.delete([job.id])
        return now or replace(job, state="cancelled")

    def _queue(self, request: JobRequest, visitor: Visitor) -> Job:
        if not self.storage.can_make_room():
            raise TooBusy("This server has no room for new results at the moment. Please try again later.")
        job = self.store.ask(request, visitor.cookie, self.address_names.name_of(visitor.address))
        self.queue.has_changed()
        return job


def configuration_of_kind(search: Job, kind: str) -> str:
    """Return the configuration of a search for one kind of constellation, "delta" or "star"."""
    for text in search.request.configurations:
        if configuration_of(text).kind == kind:
            return text
    raise Refusal(f"This search did not try a Walker {kind.capitalize()}.")
