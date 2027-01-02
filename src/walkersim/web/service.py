"""What a visitor can do, whether from a page or from a script: ask for a job, look at it, cancel it.

The pages (start_page.py, job_pages.py) and the JSON interface (api.py) call these functions and add
nothing of their own.
"""

from dataclasses import replace
from pathlib import Path

from walkersim.config import BestElevationConfig, SimulationConfig, SynthesisConfig
from walkersim.config.smallest_search import SmallestSearchConfig, ZoneSearchConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.provenance import git_state, package_versions
from walkersim.synthesis.smallest.sgp4_answer import DESIGN
from walkersim.web import job_folder
from walkersim.web.addresses import AddressNames
from walkersim.web.configuration_text import as_text, configuration_of, satellites_needed
from walkersim.web.form import Answers, configuration_from, places_in
from walkersim.web.job_commands import DESIGN_OF_SEARCH, RESULT
from walkersim.web.job_types import DesignChoice, Job, JobRequest, Visitor
from walkersim.web.jobs import JobStore, QueueLimits
from walkersim.web.latitude_bands import band_to_search
from walkersim.web.limits import (
    TOO_LONG_FORM,
    CheckedConfiguration,
    Refusal,
    TooBusy,
    check_configuration,
    checked_number,
    mistakes_refused,
)
from walkersim.web.other_question import best_elevation_question, smallest_question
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
        """Queue the search that the first page describes."""
        checked = check_configuration(as_text(configuration_from(answers)), self.settings, TOO_LONG_FORM)
        return self._ask(checked, visitor, answers.places)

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
        return self._ask(checked, visitor, places, asked_from, min_satellites_in_view)

    def _ask(
        self,
        checked: CheckedConfiguration,
        visitor: Visitor,
        places: tuple[str, ...] = (),
        asked_from: str | None = None,
        min_satellites_in_view: int = 1,
    ) -> Job:
        config = checked.config
        if isinstance(config, SmallestSearchConfig):
            kind, family = "search", f"search {config.kind}{' with sgp4' if config.test_with_sgp4 else ''}"
        elif isinstance(config, BestElevationConfig):
            kind, family = "best_elevation", f"best elevation {config.kind}"
        elif isinstance(config, SynthesisConfig):
            kind, family = "search", f"grid search {config.kind} {config.verification}"
        else:
            kind, family = "simulation", f"simulation {'with' if config.link else 'without'} link"
        request = JobRequest(
            kind,
            checked.text,
            checked.work,
            family,
            places,
            min_satellites_in_view=min_satellites_in_view,
            has_plane_limit_of_site=checked.has_plane_limit_of_site,
            asked_from=asked_from,
        )
        return self._queue(request, visitor)

    def ask_with_places(self, text: str, field: str, visitor: Visitor) -> Job:
        """Queue the search that a configuration describes, for the band that places need. `field` has the
        names of the places, one on each line."""
        config, places = check_configuration(text, self.settings).config, places_in(field)
        if isinstance(config, SimulationConfig) or getattr(config, "backhaul", None) is not None:
            raise Refusal(
                "Places can be given for a search without ground stations only. Give a latitude_range_deg."
            )
        with mistakes_refused():
            config = replace(config, latitude_range_deg=band_to_search(places))
        return self.ask_with_text(as_text(config), visitor, places)

    def ask_simulation(
        self, search: Job, orbit_height_km: float, visitor: Visitor, num_planes: int | None = None
    ) -> Job:
        """Queue a day with a design that a search found: the one with so many orbital planes at an orbit
        height, or the smallest one there."""
        folder = self.folder_of(search)
        design = job_folder.design_in(folder, search.request, orbit_height_km, num_planes)
        if design is None:
            raise Refusal("The search has found no such design, or it has not come to it yet.")
        return self._ask_day_with(job_folder.configuration_of_design(folder, design), search, visitor)

    def ask_simulation_with_sgp4(self, search: Job, visitor: Visitor) -> Job:
        """Queue a day, flown with SGP4, with the design that the test with SGP4 of a search found."""
        path = self.folder_of(search) / RESULT / DESIGN
        if search.request.kind != "search" or not path.is_file():
            raise Refusal(f"This search has found no {TERMS.constellation} with {TERMS.sgp4}.")
        return self._ask_day_with(path, search, visitor)

    def _ask_day_with(self, path: Path, search: Job, visitor: Visitor) -> Job:
        """Queue the simulation in a file that a search has written."""
        return self.ask_with_text(
            path.read_text(encoding="utf-8"),
            visitor,
            search.request.places,
            asked_from=search.id,
            min_satellites_in_view=satellites_needed(search.request),
        )

    def ask_with_more_planes(self, search: Job, visitor: Visitor) -> Job:
        """Queue a search again with a larger limit of orbital planes, or without one."""
        wider = self.with_more_planes(search)
        if wider is None:
            raise Refusal(f"This website does not take this search with more {TERMS.orbital_plane}s.")
        return self.ask_with_text(as_text(wider), visitor, search.request.places)

    def with_more_planes(self, search: Job) -> ZoneSearchConfig | None:
        """Return the same search with a larger limit of orbital planes, or without one, if this server takes
        it."""
        config = configuration_of(search.request.configuration)
        if search.request.kind not in DESIGN_OF_SEARCH or not isinstance(config, ZoneSearchConfig):
            return None
        return with_more_planes(config, self.settings)

    def ask_best_elevation(self, search: Job, num_sats: object, visitor: Visitor) -> Job:
        """Queue the question how high so many satellites can always keep one above the region of a search."""
        question = best_elevation_question(_as_asked(search), num_sats)
        return self.ask_with_text(as_text(question), visitor, search.request.places)

    def ask_smallest(self, search: Job, min_elevation_deg: object, visitor: Visitor) -> Job:
        """Queue the question how many satellites it takes for this minimum elevation in the region of a
        search."""
        question = smallest_question(_as_asked(search), min_elevation_deg)
        return self.ask_with_text(as_text(question), visitor, search.request.places)

    def ask_nearest_miss(self, search: Job, visitor: Visitor) -> Job:
        """Queue the question why fewer satellites than a search found are not enough."""
        if search.request.kind != "search":
            raise Refusal("This can be asked about a search for the smallest constellation only.")
        smallest = job_folder.smallest_in(self.folder_of(search), search.request)
        if smallest is None:
            raise Refusal("The search has not finished, or it has found no design.")
        if getattr(configuration_of(search.request.configuration), "verification", "exact") != "exact":
            raise Refusal('This is known only for a search with verification = "exact".')
        request = JobRequest(
            "nearest_miss",
            search.request.configuration,
            work=search.request.work,
            family="nearest miss",
            places=search.request.places,
            design=job_folder.as_choice(smallest),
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
        try:
            request = self._figures_request(shown)
        except Refusal:  # too large for this server, which it says to whoever asks for them
            return None
        return self.store.find(request) if request else None

    def _figures_request(self, shown: Job) -> JobRequest | None:
        """Return the job that simulates again what another job shows, and draws every figure of it."""
        if shown.request.kind == "simulation":
            text = shown.request.configuration
        elif job_folder.is_searched(self.folder_of(shown), shown.request):
            design = self.folder_of(shown) / DESIGN_OF_SEARCH[shown.request.kind]
            text = design.read_text(encoding="utf-8")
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
        config = configuration_of(search.request.configuration)
        if design.orbit_height_km not in config.orbit_height_values_km():
            raise Refusal(f"The search has no orbit height of {design.orbit_height_km:g} km.")
        kind = "star" if design.phasing is None else "delta"
        planes, sats_per_plane = self._largest_to_explain(config, kind)
        checked_number(design.num_planes, "The number of planes", *planes, is_whole=True)
        checked_number(
            design.sats_per_plane, "The number of satellites per plane", *sats_per_plane, is_whole=True
        )
        checked_number(
            design.num_planes * design.sats_per_plane,
            "The number of satellites",
            1,
            self.settings.max_satellites,
        )
        checked_number(design.inclination_deg, "The inclination", 0, 180)
        if design.phasing is not None:
            checked_number(design.phasing, "The phasing", 0, design.num_planes - 1, is_whole=True)
        elif isinstance(config, SmallestSearchConfig):
            called = "For a Walker Star, the angle between neighbouring planes"
            checked_number(design.plane_spacing_deg, called, 0.01, 180)
        request = JobRequest(
            "explanation",
            search.request.configuration,
            family="explanation",
            places=search.request.places,
            design=design,
            asked_from=search.id,
        )
        return self._queue(request, visitor)

    def _largest_to_explain(
        self, config: SmallestSearchConfig | SynthesisConfig, kind: str
    ) -> tuple[tuple[int, int], tuple[int, int]]:
        """Return the fewest and the most planes, and satellites per plane, of a design of this kind that can
        be explained: any after a search without a grid, those of the grid after the other."""
        if isinstance(config, SmallestSearchConfig):
            if kind not in config.kinds:
                raise Refusal(f"This search is not for a Walker {kind.capitalize()}.")
            return (1, self.settings.max_satellites), (1, self.settings.max_satellites)
        if kind != config.kind:
            raise Refusal(f"This search did not try a Walker {kind.capitalize()}.")
        return config.num_planes_range, config.sats_per_plane_range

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


def _as_asked(search: Job) -> ZoneSearchConfig:
    """Return the configuration of a search without a grid, without a limit of planes that only this website
    has set."""
    config = configuration_of(search.request.configuration)
    if search.request.kind not in DESIGN_OF_SEARCH or not isinstance(config, ZoneSearchConfig):
        raise Refusal("This can be asked about a search of the first page only.")
    return replace(config, max_num_planes=None) if search.request.has_plane_limit_of_site else config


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
