"""What the page of a result shows: for each kind of job its template, and what that needs from the folder."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.config import SynthesisConfig
from walkersim.plotting.stated_search import DURATION_S, StatedDesign
from walkersim.synthesis.sweep_files import SweepResult
from walkersim.web import job_folder, search_words
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_commands import PICTURES
from walkersim.web.job_types import Job
from walkersim.web.search_cost import num_designs_per_height


def _result_of_search(folder: Path, job: Job) -> dict[str, Any]:
    """Return what the page of a search shows, besides what every page of a result does."""
    search = job_folder.search_in(folder, job.request)
    config = configuration_of(job.request.configuration)
    smallest = search.smallest
    height = None
    if smallest is not None:
        (height,) = [one for one in search.heights if one.orbit_height_km == smallest.orbit_height_km]
    elif not search.heights:
        raise ValueError("nothing of the search is there")
    return {
        "found": search_words,
        "search": search,
        "smallest": smallest,
        "height": height,
        "pictures": job_folder.pictures_of(folder, DURATION_S, config.min_satellites_in_view),
    }


def _result_of_grid_search(folder: Path, job: Job) -> dict[str, Any]:
    """Return the same for a grid search, which somebody described in the text under "Advanced"."""
    config = configuration_of(job.request.configuration)
    search = job_folder.search_in(folder, job.request)
    smallest = job_folder.smallest_in(folder, job.request)
    if smallest is None and len(search.altitudes) < len(set(config.orbit_height_values_km())):
        raise ValueError("a part of the search is missing, so it is not known whether it found anything")
    return {
        "designs": job_folder.designs_in(folder, job.request),
        "smallest": smallest,
        "num_undecided": _num_undecided(search, smallest),
        "num_searched": num_designs_per_height(config),
        "pictures": job_folder.pictures_of(folder, DURATION_S, config.min_satellites_in_view),
    }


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


def _result_of_simulation(folder: Path, job: Job) -> dict[str, Any]:
    duration_s = configuration_of(job.request.configuration).duration_s
    details = json.loads((folder / "result/summary.json").read_text(encoding="utf-8"))
    return {
        "summary": details["summary"],
        "pictures": job_folder.pictures_of(folder, duration_s, satellites_needed(job.request)),
    }


def _result_of_figures(folder: Path, job: Job) -> dict[str, Any]:
    duration_s = configuration_of(job.request.configuration).duration_s
    return {"pictures": job_folder.pictures_of(folder, duration_s, satellites_needed(job.request))}


def _result_of_nearest_miss(folder: Path, job: Job) -> dict[str, Any]:
    miss = json.loads((folder / PICTURES / "nearest_miss.json").read_text(encoding="utf-8"))
    return {"miss": miss, "pictures": job_folder.pictures_of(folder, 0, satellites_needed(job.request))}


def _result_of_explanation(folder: Path, job: Job) -> dict[str, Any]:
    return {"pictures": job_folder.pictures_of(folder, 0, satellites_needed(job.request))}


@dataclass(frozen=True)
class ResultPage:
    """How the result of one kind of job is shown."""

    template: str
    content: Callable[[Path, Job], dict[str, Any]]
    """Given the folder of a job, what its template needs besides what `_job_page` gives to all."""


RESULTS = {
    "search": ResultPage("search.html", _result_of_search),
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
    if job.request.kind != "search":
        return ()
    config = configuration_of(job.request.configuration)
    return (config.kind,) if isinstance(config, SynthesisConfig) else config.kinds
