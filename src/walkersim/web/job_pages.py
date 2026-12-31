"""The pages of a job and of the queue, and the buttons on them."""

import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse

from walkersim.plotting.stated_search import DURATION_S, StatedDesign, smallest_of
from walkersim.synthesis.sweep_files import SweepResult
from walkersim.web import job_folder, wording
from walkersim.web.configuration_text import configuration_of
from walkersim.web.job_commands import PICTURES, commands_of
from walkersim.web.job_types import DesignChoice, Job
from walkersim.web.limits import checked_number, num_designs_per_height
from walkersim.web.page_setup import Form, TheJob, TheService, TheVisitor, job_of, page
from walkersim.web.queue_state import next_look_s
from walkersim.web.ring_limit import is_every_smaller_size_tried, uses_all_rings, with_more_rings
from walkersim.web.service import Service, phasing_of

router = APIRouter(include_in_schema=False)
logger = logging.getLogger(__name__)

NUMBERS_OF_A_DESIGN = {
    "orbit_height_km": "The orbit height",
    "num_planes": "The number of planes",
    "sats_per_plane": "The number of satellites per plane",
    "inclination_deg": "The inclination",
    "phasing": "The phasing",
}
"""What a message calls the fields of the forms on the page of a search."""


@router.get("/jobs/{job_id}")
def show_job(request: Request, job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Show a job. Whoever has its address can see it; only those who asked for it can cancel it."""
    try:
        return _job_page(request, job, service.store.is_wanted_by(job.id, visitor.cookie), service)
    except Exception:  # whatever is wrong with one result, its page says what there is
        job = job_of(request, job.id)  # or that it has just been deleted
        logger.exception("the page of the job %s cannot be drawn", job.id)
        return page(request, "plain.html", job=job, files=job_folder.files_of(service.folder_of(job)))


def _job_page(request: Request, job: Job, is_own: bool, service: Service) -> Response:
    """Return the result as soon as there is one, and before that how far the job is."""
    folder = service.folder_of(job)
    content = {
        "job": job,
        "config": configuration_of(job.request.configuration),
        "commands": commands_of(job.request),
        "kinds": _kinds_searched(job),
        "is_drawing": job.state == "running",
        "next_most_rings": _next_most_rings(job, service),
        "doing": service.workers.doing.get(job.id, "Starting"),
    }
    asked_from = job.request.asked_from
    content["search"] = asked_from if asked_from and service.store.get(asked_from) else None
    if job.state == "done" or (job.state == "running" and job_folder.has_answer(folder)):
        result = RESULTS[job.request.kind]
        content |= {"files": job_folder.files_of(folder), "printed": _printed(folder, job)}
        return page(request, result.template, **content, **result.content(folder, job))
    return _waiting_page(request, job, is_own, service, content)


def _waiting_page(
    request: Request, job: Job, is_own: bool, service: Service, content: dict[str, Any]
) -> Response:
    now, queue = service.store.clock(), service.queue.now()
    outlook = queue.outlook(job) if job.state == "queued" else None
    elapsed_s = now - (job.started_at or now)
    folder = service.folder_of(job)
    searches = job_folder.searches_in(folder)
    return page(
        request,
        "job.html",
        **content,
        is_own=is_own,
        outlook=outlook,
        usual_duration_s=queue.usual_duration_s(job),
        elapsed_s=elapsed_s,
        next_look_s=next_look_s(outlook.wait_s if outlook else elapsed_s),
        max_minutes=service.settings.max_minutes,
        size_tried=job_folder.size_tried(folder),
        num_heights_to_search=_num_searches(job),
        num_heights_done=sum(len(search.altitudes) for search in searches),
        table=found_so_far(searches),
    )


@router.post("/jobs/{job_id}/cancel")
def cancel(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Take back a request."""
    service.cancel(job, visitor)
    return RedirectResponse("/queue?cancelled=yes", 303)


@router.post("/jobs/{job_id}/simulate")
def simulate(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue a day with the design of one orbit height."""
    new = service.ask_simulation(job, _number(form, "orbit_height_km"), visitor)
    return RedirectResponse(f"/jobs/{new.id}", 303)


@router.post("/jobs/{job_id}/more-rings")
def more_rings(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the search again with a larger limit of rings."""
    return RedirectResponse(f"/jobs/{service.ask_with_more_rings(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/nearest-miss")
def nearest_miss(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the question why fewer satellites are not enough."""
    return RedirectResponse(f"/jobs/{service.ask_nearest_miss(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/explain")
def explain(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the question why a design is not enough."""
    num_planes = int(_number(form, "num_planes"))
    phasing = _number(form, "phasing") if form.get("phasing", "").strip() else None
    design = DesignChoice(
        orbit_height_km=_number(form, "orbit_height_km"),
        num_planes=num_planes,
        sats_per_plane=int(_number(form, "sats_per_plane")),
        inclination_deg=_number(form, "inclination_deg"),
        phasing=phasing_of(form.get("kind", ""), num_planes, phasing),
    )
    new = service.ask_explanation(job, design, visitor)
    return RedirectResponse(f"/jobs/{new.id}", 303)


@router.get("/jobs/{job_id}/files/{name:path}")
def download(job: TheJob, name: str, service: TheService) -> Response:
    """Send one file of a result. A picture is shown; everything else is saved."""
    if name == job_folder.ALL_FILES and job.state == "done":
        headers = {"Content-Disposition": f'attachment; filename="{name}"'}
        packed = job_folder.packed(service.folder_of(job))
        return StreamingResponse(packed, media_type="application/zip", headers=headers)
    path = job_folder.file_named(service.folder_of(job), name)
    if path is None:
        raise HTTPException(404, "There is no such file.")
    if path.suffix == ".png":
        # A finished picture stays as it is. One of a running job may be half written, and is not to be kept.
        cache = {"Cache-Control": "private, max-age=3600"} if job.state == "done" else {}
        return FileResponse(path, media_type="image/png", headers=cache)
    return FileResponse(path, media_type="application/octet-stream", filename=path.name)


@router.get("/queue")
def queue(request: Request, visitor: TheVisitor, service: TheService, cancelled: str = "") -> Response:
    """Show the visitor's own jobs, and of the others only that they are there."""
    own, queue = service.store.of_visitor(visitor.cookie), service.queue.now()
    return page(
        request,
        "queue.html",
        own=own,
        own_ids={job.id for job in own},
        was_cancelled=bool(cancelled),
        running=queue.running,
        waiting=queue.waiting,
        smallest={
            job.id: _smallest_if_readable(service.folder_of(job)) for job in own if job.state == "done"
        },
        now=service.store.clock(),
    )


def _result_of_search(folder: Path, job: Job) -> dict[str, Any]:
    """Return what the page of a search shows, besides what every page of a result does."""
    configs = [configuration_of(text) for text in job.request.configurations]
    designs, searches = job_folder.stated_designs(folder), job_folder.searches_in(folder)
    smallest = smallest_of(designs)
    if smallest is None and sum(len(search.altitudes) for search in searches) < _num_searches(job):
        raise ValueError("a part of the search is missing, so it is not known whether it found anything")
    comparison = ""
    if smallest is not None:
        most_rings = configs[0].num_planes_range[1]
        comparison = wording.comparison_in_words(smallest, designs, _kinds_searched(job), most_rings)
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
        "pictures": job_folder.pictures_of(folder, DURATION_S),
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


def _next_most_rings(job: Job, service: Service) -> int | None:
    """Return up to how many rings one click searches again, or None if this server does not take more."""
    wider = with_more_rings(job.request, service.settings)
    return wider and configuration_of(wider.configuration).num_planes_range[1]


def _result_of_simulation(folder: Path, job: Job) -> dict[str, Any]:
    duration_s = configuration_of(job.request.configuration).duration_s
    details = json.loads((folder / "result/summary.json").read_text(encoding="utf-8"))
    return {"summary": details["summary"], "pictures": job_folder.pictures_of(folder, duration_s)}


def _result_of_nearest_miss(folder: Path, job: Job) -> dict[str, Any]:
    miss = json.loads((folder / PICTURES / "nearest_miss.json").read_text(encoding="utf-8"))
    return {"miss": miss, "pictures": job_folder.pictures_of(folder, 0)}


def _result_of_explanation(folder: Path, job: Job) -> dict[str, Any]:
    return {"pictures": job_folder.pictures_of(folder, 0)}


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
}


def found_so_far(searches: Sequence[SweepResult]) -> list[dict[str, Any]]:
    """Return a row per orbit height, lowest first: the height, and by the kind of constellation the smallest
    number of satellites. It is None if none is enough, and missing if this has not been searched yet.
    `at_limit` has the kinds whose number has all the rings that were allowed."""
    rows: dict[float, dict[str, Any]] = {}
    for search in searches:
        for altitude in search.altitudes:
            row = rows.setdefault(
                altitude.orbit_height_km, {"height_km": altitude.orbit_height_km, "at_limit": []}
            )
            found = altitude.selected
            row[search.config.kind] = found and found.num_sats
            if found and uses_all_rings(found.num_planes, search.config):
                row["at_limit"].append(search.config.kind)
    return [rows[height_km] for height_km in sorted(rows)]


def _printed(folder: Path, job: Job) -> str:
    """Return what the commands printed that did the work: one, or two searches."""
    numbers = range(1, len(job.request.configurations) + 1)
    return "\n\n".join(job_folder.printed_by(folder, number).strip() for number in numbers)


def _kinds_searched(job: Job) -> list[str]:
    """Return the kinds of constellation that a job searches, "delta" and "star"."""
    if job.request.kind != "search":
        return []
    return [configuration_of(text).kind for text in job.request.configurations]


def _num_searches(job: Job) -> int:
    """Return how many orbit heights a job searches, counted once for each arrangement of the rings."""
    if job.request.kind != "search":
        return 0
    configs = [configuration_of(text) for text in job.request.configurations]
    return sum(len(set(config.orbit_height_values_km())) for config in configs)


def _smallest_if_readable(folder: Path) -> StatedDesign | None:
    """Return the smallest design of a search for the list of all jobs, which one damaged result must not
    stop."""
    try:
        return smallest_of(job_folder.stated_designs(folder))
    except (ValueError, KeyError, TypeError, OSError):
        logger.exception("the designs in %s cannot be read", folder)
        return None


def _number(form: dict[str, str], name: str) -> float:
    """Return a field of a form as a number. The service checks it against the search."""
    return checked_number(form.get(name, ""), NUMBERS_OF_A_DESIGN[name], -1_000_000, 1_000_000)
