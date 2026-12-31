"""The pages of a job and of the queue, and the buttons on them."""

import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse

from walkersim.plotting.stated_search import StatedDesign, smallest_of
from walkersim.web import job_folder
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_commands import commands_to_repeat
from walkersim.web.job_types import DesignChoice, Job
from walkersim.web.limits import checked_number
from walkersim.web.page_setup import Form, TheJob, TheService, TheVisitor, job_of, page
from walkersim.web.plane_limit import with_more_planes
from walkersim.web.queue_state import next_look_s
from walkersim.web.results import RESULTS, found_so_far, kinds_searched, num_searches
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
def show_job(
    request: Request, job: TheJob, visitor: TheVisitor, service: TheService, engineers: str = ""
) -> Response:
    """Show a job. Whoever has its address can see it; only those who asked for it can cancel it. With
    `engineers`, the part of a result that is for them is open."""
    try:
        is_own = service.store.is_wanted_by(job.id, visitor.cookie)
        return _job_page(request, job, is_own, service, is_open_for_engineers=bool(engineers))
    except Exception:  # whatever is wrong with one result, its page says what there is
        job = job_of(request, job.id)  # or that it has just been deleted
        logger.exception("the page of the job %s cannot be drawn", job.id)
        return page(request, "plain.html", job=job, files=job_folder.files_of(service.folder_of(job)))


def _job_page(
    request: Request, job: Job, is_own: bool, service: Service, *, is_open_for_engineers: bool
) -> Response:
    """Return the result as soon as there is one, and before that how far the job is."""
    folder = service.folder_of(job)
    content = {
        "job": job,
        "config": configuration_of(job.request.configuration),
        "needed": satellites_needed(job.request),
        "commands": commands_to_repeat(job.request),
        "kinds": kinds_searched(job),
        "is_drawing": job.state == "running",
        "next_most_planes": _next_most_planes(job, service),
        "doing": service.workers.doing.get(job.id, "Starting"),
    }
    asked_from = job.request.asked_from
    content["search"] = asked_from if asked_from and service.store.get(asked_from) else None
    if job.state == "done" or (job.state == "running" and job_folder.has_answer(folder)):
        result = RESULTS[job.request.kind]
        content |= _figures_for_engineers(job, service) | {"is_open_for_engineers": is_open_for_engineers}
        content |= {"files": job_folder.files_of(folder), "printed": _printed(folder, job)}
        return page(request, result.template, **content, **result.content(folder, job))
    return _waiting_page(request, job, is_own, service, content)


def _figures_for_engineers(job: Job, service: Service) -> dict[str, Any]:
    """Return the job that draws the engineers' figures of a result, if there is one, and those that it has
    drawn."""
    figures = service.figures_of(job)
    if figures is None:
        return {"figures": None, "engineers_pictures": []}
    duration_s = configuration_of(figures.request.configuration).duration_s
    return {
        "figures": figures,
        "engineers_pictures": job_folder.pictures_of(
            service.folder_of(figures), duration_s, satellites_needed(figures.request)
        ),
    }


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
        num_heights_to_search=num_searches(job),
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


@router.post("/jobs/{job_id}/more-planes")
def more_planes(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the search again with a larger limit of orbital planes."""
    return RedirectResponse(f"/jobs/{service.ask_with_more_planes(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/nearest-miss")
def nearest_miss(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the question why fewer satellites are not enough."""
    return RedirectResponse(f"/jobs/{service.ask_nearest_miss(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/figures")
def figures(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the engineers' figures. They appear on the page from which they were asked for."""
    service.ask_figures(job, visitor)
    return RedirectResponse(f"/jobs/{job.id}?engineers=yes#engineers", 303)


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


def _printed(folder: Path, job: Job) -> str:
    """Return what the commands printed that did the work: one, or two searches."""
    numbers = range(1, len(job.request.configurations) + 1)
    return "\n\n".join(job_folder.printed_by(folder, number).strip() for number in numbers)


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


def _next_most_planes(job: Job, service: Service) -> int | None:
    """Return up to how many orbital planes one click searches again, or None if this server takes no more."""
    wider = with_more_planes(job.request, service.settings)
    return wider and configuration_of(wider.configuration).num_planes_range[1]
