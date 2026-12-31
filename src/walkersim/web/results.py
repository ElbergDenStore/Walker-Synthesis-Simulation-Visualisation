"""What the page of a result shows: for each kind of job its template, and what that needs from the folder."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.plotting.stated_search import DURATION_S, StatedDesign, smallest_of
from walkersim.synthesis.sweep_files import SweepResult
from walkersim.web import job_folder, wording
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_commands import PICTURES
from walkersim.web.job_types import Job
from walkersim.web.limits import num_designs_per_height
from walkersim.web.plane_limit import is_every_smaller_size_tried, uses_all_planes


def _result_of_search(folder: Path, job: Job) -> dict[str, Any]:
    """Return what the page of a search shows, besides what every page of a result does."""
    configs = [configuration_of(text) for text in job.request.configurations]
    designs, searches = job_folder.stated_designs(folder), job_folder.searches_in(folder)
    smallest = smallest_of(designs)
    if smallest is None and sum(len(search.altitudes) for search in searches) < num_searches(job):
        raise ValueError("a part of the search is missing, so it is not known whether it found anything")
    comparison = ""
    if smallest is not None:
        most_planes = configs[0].num_planes_range[1]
        comparison = wording.comparison_in_words(smallest, designs, kinds_searched(job), most_planes)
    return {
        "designs": designs,
        "smallest": smallest,
        "configs": configs,
        "comparison": comparison,
        "table": found_so_far(searches),
        "is_every_smaller_size_tried": smallest is not None
        and is_every_smaller_size_tried(smallest, configs),
        "num_undecided": _num_undecided(searches, smallest),
        "num_searched": {config.kind: num_designs_per_height(config) for config in configs},
        "pictures": job_folder.pictures_of(folder, DURATION_S, configs[0].min_satellites_in_view),
    }


def _num_undecided(searches: Sequence[SweepResult], smallest: StatedDesign | None) -> int:
    """Return how many designs could not be decided that would have been a better answer: those with fewer
    satellites at the height of the smallest one, or all of them if nothing was found."""
    altitudes = [altitude for search in searches for altitude in search.altitudes]
    if smallest is None:
        return sum(len(altitude.undecided_indices) for altitude in altitudes)
    return sum(
        size.num_undecided
        for altitude in altitudes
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
    "simulation": ResultPage("simulation.html", _result_of_simulation),
    "nearest_miss": ResultPage("nearest_miss.html", _result_of_nearest_miss),
    "explanation": ResultPage("explanation.html", _result_of_explanation),
    "figures": ResultPage("figures.html", _result_of_figures),
}


def found_so_far(searches: Sequence[SweepResult]) -> list[dict[str, Any]]:
    """Return a row per orbit height, lowest first: the height, and by the kind of constellation the smallest
    number of satellites. It is None if none is enough, and missing if this has not been searched yet.
    `at_limit` has the kinds whose number has all the planes that were allowed."""
    rows: dict[float, dict[str, Any]] = {}
    for search in searches:
        for altitude in search.altitudes:
            row = rows.setdefault(
                altitude.orbit_height_km, {"height_km": altitude.orbit_height_km, "at_limit": []}
            )
            found = altitude.selected
            row[search.config.kind] = found and found.num_sats
            if found and uses_all_planes(found.num_planes, search.config):
                row["at_limit"].append(search.config.kind)
    return [rows[height_km] for height_km in sorted(rows)]


def kinds_searched(job: Job) -> list[str]:
    """Return the kinds of constellation that a job searches, "delta" and "star"."""
    if job.request.kind != "search":
        return []
    return [configuration_of(text).kind for text in job.request.configurations]


def num_searches(job: Job) -> int:
    """Return how many orbit heights a job searches, counted once for each kind of constellation."""
    if job.request.kind != "search":
        return 0
    configs = [configuration_of(text) for text in job.request.configurations]
    return sum(len(set(config.orbit_height_values_km())) for config in configs)
