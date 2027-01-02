"""The pages of a job and of the queue, and the buttons on them."""

import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse

from walkersim.config import SynthesisConfig
from walkersim.web import job_folder
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.how_far import how_far
from walkersim.web.job_commands import DESIGN_OF_SEARCH, commands_to_repeat
from walkersim.web.job_types import DesignChoice, Job
from walkersim.web.limits import checked_number
from walkersim.web.page_setup import Form, TheJob, TheService, TheVisitor, job_of, page
from walkersim.web.queue_state import next_look_s
from walkersim.web.real_orbits import IDEAL_ORBITS_ONLY
from walkersim.web.results import (
    answer_in_short,
    holds_for_followed,
    kinds_searched,
    result_page_of,
    words_of,
)
from walkersim.web.service import Service, phasing_of

router = APIRouter(include_in_schema=False)
logger = logging.getLogger(__name__)

NUMBERS_OF_A_DESIGN = {
    "orbit_height_km": "The orbit height",
    "num_planes": "The number of planes",
    "sats_per_plane": "The number of satellites per plane",
    "inclination_deg": "The inclination",
    "phasing": "The phasing",
    "plane_spacing_deg": "The angle between neighbouring planes",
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
    if job.request.is_outdated:
        return page(request, "plain.html", job=job, files=job_folder.files_of(folder))
    content = {
        "job": job,
        "config": configuration_of(job.request.configuration),
        "needed": satellites_needed(job.request),
        "commands": commands_to_repeat(job.request),
        "kinds": kinds_searched(job),
        "is_grid": isinstance(configuration_of(job.request.configuration), SynthesisConfig),
        "is_drawing": job.state == "running",
        "wider": service.with_more_planes(job),
        "search_minutes": service.settings.search_minutes,
        "ideal_orbits_only": IDEAL_ORBITS_ONLY,
        "doing": service.workers.doing.get(job.id, "Starting"),
    }
    search = service.store.get(job.request.asked_from) if job.request.asked_from else None
    content["asked_from"] = search.id if search else None
    is_sgp4 = getattr(content["config"], "propagator", "") == "sgp4"  # of which nothing is proven
    content["band_proven"] = _band_proven(search) if search and not is_sgp4 else None
    if content["band_proven"] and job.request.kind == "simulation":
        content["holds_for"] = holds_for_followed(
            service.folder_of(search), search.request, content["config"]
        )
    if job.state == "done" or (job.state == "running" and job_folder.is_searched(folder, job.request)):
        result = result_page_of(job)
        content |= _figures_for_engineers(job, service) | {"is_open_for_engineers": is_open_for_engineers}
        content |= {"files": job_folder.files_of(folder), "printed": job_folder.printed_by(folder, 1).strip()}
        return page(request, result.template, **content, **result.content(folder, job, service.settings))
    return _waiting_page(request, job, is_own, service, content)


def _band_proven(search: Job) -> tuple[float, float] | None:
    """Return the latitudes that every design of a search is proven to cover. None after a sampled search."""
    config = configuration_of(search.request.configuration)
    is_sampled = isinstance(config, SynthesisConfig) and config.verification != "exact"
    return None if is_sampled or not hasattr(config, "orbit_height_values_km") else config.latitude_range_deg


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
    search = None if content["is_grid"] else job_folder.search_in(folder, job.request)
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
        found=words_of(job),
        search=search,
        how_far=how_far(search) if search and job.state == "running" else "",
        is_search_with_result=job.request.kind in DESIGN_OF_SEARCH and not content["is_grid"],
        size_tried=job_folder.size_tried(folder) if content["is_grid"] else None,
    )


@router.post("/jobs/{job_id}/cancel")
def cancel(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Take back a request."""
    service.cancel(job, visitor)
    return RedirectResponse("/queue?cancelled=yes", 303)


@router.post("/jobs/{job_id}/simulate")
def simulate(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue a day with one of the designs that a search has found."""
    num_planes = int(_number(form, "num_planes")) if "num_planes" in form else None
    new = service.ask_simulation(job, _number(form, "orbit_height_km"), visitor, num_planes)
    return RedirectResponse(f"/jobs/{new.id}", 303)


@router.post("/jobs/{job_id}/simulate-sgp4")
def simulate_with_sgp4(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue a day with the design that the test with SGP4 has found, flown with SGP4."""
    return RedirectResponse(f"/jobs/{service.ask_simulation_with_sgp4(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/more-planes")
def more_planes(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the search again with a larger limit of orbital planes, or without one."""
    return RedirectResponse(f"/jobs/{service.ask_with_more_planes(job, visitor).id}", 303)


@router.post("/jobs/{job_id}/best-elevation")
def best_elevation(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the other question about the region of a search: how good can so many satellites be?"""
    new = service.ask_best_elevation(job, form.get("num_sats", ""), visitor)
    return RedirectResponse(f"/jobs/{new.id}", 303)


@router.post("/jobs/{job_id}/smallest")
def smallest(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue it the other way round: how many satellites does it take for this minimum elevation?"""
    new = service.ask_smallest(job, form.get("min_elevation_deg", ""), visitor)
    return RedirectResponse(f"/jobs/{new.id}", 303)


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
    kind, phasing = form.get("kind", ""), _number_if_given(form, "phasing")
    design = DesignChoice(
        orbit_height_km=_number(form, "orbit_height_km"),
        num_planes=num_planes,
        sats_per_plane=int(_number(form, "sats_per_plane")),
        inclination_deg=_number(form, "inclination_deg"),
        phasing=phasing_of(kind, num_planes, phasing),
        plane_spacing_deg=None if kind == "delta" else _number_if_given(form, "plane_spacing_deg"),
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
        answers={
            job.id: _answer_if_readable(service.folder_of(job), job) for job in own if job.state == "done"
        },
        now=service.store.clock(),
    )


def _answer_if_readable(folder: Path, job: Job) -> str:
    """Return the answer of a search for the list of all jobs, which one damaged result must not stop."""
    try:
        return "" if job.request.is_outdated else answer_in_short(folder, job)
    except (ValueError, KeyError, TypeError, OSError):
        logger.exception("the designs in %s cannot be read", folder)
        return ""


def _number(form: dict[str, str], name: str) -> float:
    """Return a field of a form as a number. The service checks it against the search."""
    return checked_number(form.get(name, ""), NUMBERS_OF_A_DESIGN[name], -1_000_000, 1_000_000)


def _number_if_given(form: dict[str, str], name: str) -> float | None:
    return _number(form, name) if form.get(name, "").strip() else None
