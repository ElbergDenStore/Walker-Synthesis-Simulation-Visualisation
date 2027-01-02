"""What the page of a result shows: for each kind of job its template, and what that needs from the folder and
from the settings of the server."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.plotting.plain_words import satellites_in_words
from walkersim.plotting.stated_search import DURATION_S, StatedDesign
from walkersim.synthesis.best_elevation.search_result import BestElevationResult
from walkersim.synthesis.smallest.lower_orbits import elevation_with_room_deg, has_room
from walkersim.synthesis.smallest.sgp4_answer import read_sgp4_answer
from walkersim.synthesis.sweep_files import SweepResult
from walkersim.web import elevation_words, job_folder, search_words, sgp4_words
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_commands import DESIGN_OF_SEARCH, PICTURES, RESULT
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.other_question import higher_elevation_after, more_satellites_after, with_room_after
from walkersim.web.real_orbits import IDEAL_ORBITS_ONLY, ask_instead, what_it_holds_for
from walkersim.web.search_cost import num_designs_per_height
from walkersim.web.settings import ServerSettings


def _result_of_search(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    """Return what the page of a search shows, besides what every page of a result does."""
    search = job_folder.search_in(folder, job.request)
    config = configuration_of(job.request.configuration)
    smallest = search.smallest
    sgp4 = read_sgp4_answer(folder / RESULT) if config.test_with_sgp4 else None
    height = None
    if smallest is not None:
        (height,) = [one for one in search.heights if one.orbit_height_km == smallest.orbit_height_km]
    elif not search.heights:
        raise ValueError("nothing of the search is there")
    return {
        "found": search_words,
        "search": search,
        "smallest": smallest,
        "sgp4": sgp4,
        "sgp4_words": sgp4_words,
        "height": height,
        "whether_fewer": search_words.whether_fewer(search),
        "holds_for": smallest and what_it_holds_for(smallest, config, search.has_room),
        "without_room": search.without_room,
        "ask_instead": smallest and ask_instead(config, search.elevation_with_room_deg),
        "with_room": with_room_after(search, settings),
        "other_question": more_satellites_after(config, smallest and smallest.num_sats, settings),
        "pictures": job_folder.pictures_of(folder, DURATION_S, config.min_satellites_in_view),
    }


def _result_of_best_elevation(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    """Return the same for the highest elevation that so many satellites guarantee."""
    search = job_folder.search_in(folder, job.request)
    if not search.heights:
        raise ValueError("nothing of the search is there")
    config, best = search.config, search.best
    return {
        "found": elevation_words,
        "search": search,
        "best": best,
        "height": best and elevation_words.height_of(best, search),
        "searched": search_words.family(config),
        "other_question": higher_elevation_after(config, best and best.min_elevation_deg, settings),
        "pictures": job_folder.pictures_of(folder, DURATION_S, config.min_satellites_in_view),
    }


def _result_of_grid_search(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    """Return the same for a grid search, which somebody described in the text under "Advanced"."""
    config = configuration_of(job.request.configuration)
    search = job_folder.search_in(folder, job.request)
    smallest = job_folder.smallest_in(folder, job.request)
    if smallest is None and len(search.altitudes) < len(set(config.orbit_height_values_km())):
        raise ValueError("a part of the search is missing, so it is not known whether it found anything")
    designs = job_folder.designs_in(folder, job.request)
    return {
        "designs": designs,
        "without_room": [design for design in designs if _has_no_room(design, config)],
        "smallest": smallest,
        "num_undecided": _num_undecided(search, smallest),
        "holds_for": _holds_for(smallest, config),
        "num_searched": num_designs_per_height(config),
        "pictures": job_folder.pictures_of(folder, DURATION_S, config.min_satellites_in_view),
    }


def _has_no_room(design: StatedDesign, config: SynthesisConfig) -> bool:
    """Return whether a design of a grid search has too little margin for real orbits. After a sampled search
    nothing is known of it."""
    return design.margin_deg is not None and not has_room(design, config.min_elevation_deg)


def _holds_for(design: StatedDesign | None, config: SynthesisConfig) -> str:
    """Return for which orbits a design of a grid search is proven, and what to do if it has no room for real
    ones. Empty if it is not proven."""
    if design is None or design.margin_deg is None:
        return ""
    if not _has_no_room(design, config):
        return what_it_holds_for(design, config, has_room=True)
    with_room_deg = elevation_with_room_deg(design.orbit_height_km * 1e3, config.min_elevation_deg)
    return f"{what_it_holds_for(design, config, has_room=False)} {ask_instead(config, with_room_deg)}"


def _design_followed(
    folder: Path, request: JobRequest, simulation: SimulationConfig
) -> job_folder.Found | None:
    """Return the design of a search that a simulation follows. None if the search has no such design."""
    followed = simulation.constellation
    for design in job_folder.designs_in(folder, request):
        path = job_folder.configuration_of_design(folder, design)
        if design.num_planes == followed.num_planes and path.is_file():
            if configuration_of(path.read_text(encoding="utf-8")).constellation == followed:
                return design
    return None


def holds_for_followed(folder: Path, request: JobRequest, simulation: SimulationConfig) -> str:
    """Return the same for any design of a search, in the `folder` of its job, that a simulation follows
    ("Look at it")."""
    design = _design_followed(folder, request, simulation)
    search, config = job_folder.search_in(folder, request), configuration_of(request.configuration)
    if design is None:  # the search has other designs by now, or was deleted
        return IDEAL_ORBITS_ONLY
    if isinstance(search, SweepResult):
        return _holds_for(design, config)
    if isinstance(search, BestElevationResult):
        (rated,) = [one for height in search.heights for one in height.designs if one.design == design]
        return f"{IDEAL_ORBITS_ONLY} {elevation_words.if_lower(rated)}"
    if design not in search.without_room:
        return what_it_holds_for(design, config, has_room=True)
    instead = ask_instead(config, search.elevation_with_room_deg)
    return f"{what_it_holds_for(design, config, has_room=False)} {instead}"


def _num_undecided(search: SweepResult, smallest: StatedDesign | None) -> int:
    """Return how many designs of a grid could not be decided that would have been a better answer: those with
    fewer satellites at the height of the smallest one, or all of them if nothing was found."""
    if smallest is None:
        return sum(len(altitude.undecided_indices) for altitude in search.altitudes)
    return sum(
        size.num_undecided
        for altitude in search.altitudes
        if altitude.orbit_height_km == smallest.orbit_height_km
        for size in altitude.sizes
        if size.num_sats < smallest.num_sats
    )


def _result_of_simulation(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    duration_s = configuration_of(job.request.configuration).duration_s
    details = json.loads((folder / "result/summary.json").read_text(encoding="utf-8"))
    return {
        "summary": details["summary"],
        "pictures": job_folder.pictures_of(folder, duration_s, satellites_needed(job.request)),
    }


def _result_of_figures(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    duration_s = configuration_of(job.request.configuration).duration_s
    return {"pictures": job_folder.pictures_of(folder, duration_s, satellites_needed(job.request))}


def _result_of_nearest_miss(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    miss = json.loads((folder / PICTURES / "nearest_miss.json").read_text(encoding="utf-8"))
    return {"miss": miss, "pictures": job_folder.pictures_of(folder, 0, satellites_needed(job.request))}


def _result_of_explanation(folder: Path, job: Job, settings: ServerSettings) -> dict[str, Any]:
    return {"pictures": job_folder.pictures_of(folder, 0, satellites_needed(job.request))}


@dataclass(frozen=True)
class ResultPage:
    """How the result of one kind of job is shown."""

    template: str
    content: Callable[[Path, Job, ServerSettings], dict[str, Any]]
    """Given the folder of a job and the settings of the server, what its template needs besides what
    `_job_page` gives to all."""


RESULTS = {
    "search": ResultPage("search.html", _result_of_search),
    "best_elevation": ResultPage("best_elevation.html", _result_of_best_elevation),
    "grid search": ResultPage("grid_search.html", _result_of_grid_search),
    "simulation": ResultPage("simulation.html", _result_of_simulation),
    "nearest_miss": ResultPage("nearest_miss.html", _result_of_nearest_miss),
    "explanation": ResultPage("explanation.html", _result_of_explanation),
    "figures": ResultPage("figures.html", _result_of_figures),
}


def result_page_of(job: Job) -> ResultPage:
    """Return how the result of a job is shown. A grid search has a page of its own, because it says less."""
    is_grid = isinstance(configuration_of(job.request.configuration), SynthesisConfig)
    return RESULTS["grid search" if is_grid and job.request.kind == "search" else job.request.kind]


def kinds_searched(job: Job) -> tuple[str, ...]:
    """Return the kinds of constellation that a job searches, "delta" and "star"."""
    if job.request.kind not in DESIGN_OF_SEARCH:
        return ()
    config = configuration_of(job.request.configuration)
    return (config.kind,) if isinstance(config, SynthesisConfig) else config.kinds


def words_of(job: Job) -> ModuleType:
    """Return the functions that say in words what a search has found, for its page and while it runs."""
    return elevation_words if job.request.kind == "best_elevation" else search_words


def answer_in_short(folder: Path, job: Job) -> str:
    """Return the answer of a search for a list, "45 satellites at 1000 km" or "24.99° with 60 satellites".
    Empty if it has none, or if the job is no search."""
    if job.request.kind == "best_elevation":
        search = job_folder.search_in(folder, job.request)
        if search is None or search.best is None:
            return ""
        num_sats = search.best.design.num_sats
        return (
            f"{elevation_words.degrees(search.best.min_elevation_deg)} with {satellites_in_words(num_sats)}"
        )
    smallest = job_folder.smallest_in(folder, job.request)
    if smallest is None:
        return ""
    return f"{satellites_in_words(smallest.num_sats)} at {smallest.orbit_height_km:g} km"
