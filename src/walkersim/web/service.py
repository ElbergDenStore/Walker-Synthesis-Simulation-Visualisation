"""What a visitor can do, whether from a page or from a script: ask for a job, look at it, cancel it.

The pages (start_page.py, job_pages.py) and the JSON interface (api.py) call these functions and add
nothing of their own.
"""

from dataclasses import replace
from pathlib import Path

from walkersim.config import SynthesisConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.plotting.stated_search import smallest_of
from walkersim.provenance import git_state, package_versions
from walkersim.web import job_folder
from walkersim.web.addresses import AddressNames
from walkersim.web.configuration_text import as_text, configuration_of, satellites_needed
from walkersim.web.form import Answers, configurations_of, places_in
from walkersim.web.job_commands import SMALLEST_DESIGN
from walkersim.web.job_types import DesignChoice, Job, JobRequest, Visitor
from walkersim.web.jobs import JobStore, QueueLimits
from walkersim.web.latitude_bands import band_to_search
from walkersim.web.limits import (
    WORDS_OF_THE_FORM,
    Refusal,
    TooBusy,
    check_configuration,
    checked_number,
    mistakes_refused,
)
from walkersim.web.plane_limit import with_more_planes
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
        """Queue the search that the first page describes. For both kinds of constellation it is one job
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
            places=answers.places,
            second_configuration=others[0].text if others else None,
        )
        return self._queue(request, visitor)

    def ask_with_text(
        self,
        text: str,
        visitor: Visitor,
        places: tuple[str, ...] = (),
        asked_from: str | None = None,
        min_satellites_in_view: int = 1,
    ) -> Job:
        """Queue the search or the simulation that a configuration describes. For a simulation of a design
        that a search found, `min_satellites_in_view` is what that search wanted."""
        checked = check_configuration(text, self.settings)
        config = checked.config
        if isinstance(config, SynthesisConfig):
            kind, family = "search", f"search {config.kind} {config.verification}"
        else:
            kind, family = "simulation", f"simulation {'with' if config.link else 'without'} link"
        request = JobRequest(
            kind,
            checked.text,
            checked.work,
            family,
            places,
            min_satellites_in_view=min_satellites_in_view,
            asked_from=asked_from,
        )
        return self._queue(request, visitor)

    def ask_with_places(self, text: str, field: str, visitor: Visitor) -> Job:
        """Queue the search that a configuration describes, for the band that places need. `field` has the
        names of the places, one on each line."""
        config, places = check_configuration(text, self.settings).config, places_in(field)
        if not isinstance(config, SynthesisConfig) or config.backhaul is not None:
            raise Refusal(
                "Places can be given for a search without ground stations only. Give a latitude_range_deg."
            )
        with mistakes_refused():
            config = replace(config, latitude_range_deg=band_to_search(places))
        return self.ask_with_text(as_text(config), visitor, places)

    def ask_simulation(self, search: Job, orbit_height_km: float, visitor: Visitor) -> Job:
        """Queue a day with the smallest design that a search found at one orbit height."""
        folder = self.folder_of(search)
        designs = job_folder.stated_designs(folder)
        design = smallest_of(one for one in designs if one.orbit_height_km == orbit_height_km)
        if design is None:
            raise Refusal("The search has not finished, or it has no design at that height.")
        path = job_folder.configuration_of_design(folder, design)
        text = path.read_text(encoding="utf-8")
        return self.ask_with_text(
            text,
            visitor,
            search.request.places,
            asked_from=search.id,
            min_satellites_in_view=design.min_satellites_in_view,
        )

    def ask_with_more_planes(self, search: Job, visitor: Visitor) -> Job:
        """Queue a search again, with the next larger limit of orbital planes."""
        request = with_more_planes(search.request, self.settings)
        if request is None:
            raise Refusal(f"This server does not take this search with more {TERMS.orbital_plane}s.")
        return self._queue(request, visitor)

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
            places=search.request.places,
            design=job_folder.as_choice(smallest),
            second_configuration=search.request.second_configuration,
            asked_from=search.id,
        )
        return self._queue(request, visitor)

    def ask_figures(self, shown: Job, visitor: Visitor) -> Job:
        """Queue the engineers' figures of what a search or a simulation shows."""
        request = self._figures_request(shown)
        if request is None:
            raise Refusal("There is no constellation to draw figures of.")
        return self._queue(request, visitor)

    def figures_of(self, shown: Job) -> Job | None:
        """Return the job with the engineers' figures of a search or a simulation, if there is one."""
        request = self._figures_request(shown)
        return self.store.find(request) if request else None

    def _figures_request(self, shown: Job) -> JobRequest | None:
        """Return the job that simulates again what another job shows, and draws every figure of it."""
        if shown.request.kind == "simulation":
            text = shown.request.configuration
        elif shown.request.kind == "search" and job_folder.has_answer(self.folder_of(shown)):
            text = (self.folder_of(shown) / SMALLEST_DESIGN).read_text(encoding="utf-8")
        else:
            return None
        checked = check_configuration(text, self.settings)
        family = f"figures {'with' if checked.config.link else 'without'} link"
        return JobRequest(
            "figures",
            checked.text,
            checked.work,
            family,
            shown.request.places,
            min_satellites_in_view=satellites_needed(shown.request),
            asked_from=shown.id,
        )

    def ask_explanation(self, search: Job, design: DesignChoice, visitor: Visitor) -> Job:
        """Queue the question why a design does not cover the region of a search. Without a phasing it is a
        Walker Star."""
        if search.request.kind != "search":
            raise Refusal("Only the designs of a search can be explained.")
        text = configuration_of_kind(search, "star" if design.phasing is None else "delta")
        config = configuration_of(text)
        if design.orbit_height_km not in config.orbit_height_values_km():
            raise Refusal(f"The search has no orbit height of {design.orbit_height_km:g} km.")
        checked_number(design.num_planes, "The number of planes", *config.num_planes_range, is_whole=True)
        checked_number(
            design.sats_per_plane,
            "The number of satellites per plane",
            *config.sats_per_plane_range,
            is_whole=True,
        )
        checked_number(design.inclination_deg, "The inclination", 0, 180)
        if design.phasing is not None:
            checked_number(design.phasing, "The phasing", 0, design.num_planes - 1, is_whole=True)
        request = JobRequest(
            "explanation",
            text,
            family=f"explanation {config.verification}",
            places=search.request.places,
            design=design,
            asked_from=search.id,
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


def phasing_of(kind: str, num_planes: int, phasing: float | None) -> float | None:
    """Return the phasing that a visitor gave for a design of a kind, "delta" or "star", or of an unknown kind
    if it is empty. A Star has none to choose; the half of its planes, which tables print, is accepted."""
    if kind == "star" and phasing is not None and phasing != num_planes / 2:
        raise Refusal(
            f"A Walker Star of {num_planes} planes always has the phasing {num_planes / 2:g}. Leave it empty."
        )
    if kind == "delta" and phasing is None:
        raise Refusal(f"A Walker Delta needs a phasing: a whole number from 0 to {num_planes - 1}.")
    return None if kind == "star" else phasing


def configuration_of_kind(search: Job, kind: str) -> str:
    """Return the configuration of a search for one kind of constellation, "delta" or "star"."""
    for text in search.request.configurations:
        if configuration_of(text).kind == kind:
            return text
    raise Refusal(f"This search did not try a Walker {kind.capitalize()}.")
