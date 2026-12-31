"""The pages of a job and of the queue, and the buttons on them."""

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse

from walkersim.config import SynthesisConfig
from walkersim.plotting.stated_search import StatedDesign
from walkersim.web import job_folder
from walkersim.web.job_commands import commands_of
from walkersim.web.job_types import DesignChoice, Job
from walkersim.web.limits import checked_number, num_designs_per_height
from walkersim.web.page_setup import Form, TheJob, TheService, TheVisitor, job_of, page
from walkersim.web.queue_state import next_look_s
from walkersim.web.service import Service
from walkersim.web.wording import configuration_of

router = APIRouter(include_in_schema=False)
logger = logging.getLogger(__name__)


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
    folder = service.folder_of(job)
    config = configuration_of(job.request.configuration)
    content = {
        "job": job,
        "config": config,
        "pictures": job_folder.pictures_of(folder),
        "commands": commands_of(job.request),
    }
    if job.state != "done":
        now, queue = service.store.clock(), service.queue.now()
        outlook = queue.outlook(job) if job.state == "queued" else None
        elapsed_s = now - (job.started_at or now)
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
            doing=service.workers.doing.get(job.id, "Starting"),
            heights=job_folder.heights_done(folder),
        )
    content |= {"files": job_folder.files_of(folder), "printed": job_folder.printed_by(folder)}
    if job.request.kind == "search":
        content |= _result_of_search(folder, config)
    elif job.request.kind == "simulation":
        details = json.loads((folder / "result/summary.json").read_text(encoding="utf-8"))
        content["summary"] = details["summary"]
    return page(request, f"{job.request.kind}.html", **content)


@router.post("/jobs/{job_id}/cancel")
def cancel(job: TheJob, visitor: TheVisitor, service: TheService) -> Response:
    """Take back a request."""
    service.cancel(job, visitor)
    return RedirectResponse("/queue", 303)


@router.post("/jobs/{job_id}/simulate")
def simulate(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue a day with the design of one orbit height."""
    new = service.ask_simulation(job, _number(form, "orbit_height_km"), visitor)
    return RedirectResponse(f"/jobs/{new.id}", 303)


@router.post("/jobs/{job_id}/explain")
def explain(job: TheJob, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue the question why a design is not enough."""
    design = DesignChoice(
        orbit_height_km=_number(form, "orbit_height_km"),
        num_planes=int(_number(form, "num_planes")),
        sats_per_plane=int(_number(form, "sats_per_plane")),
        inclination_deg=_number(form, "inclination_deg"),
        phasing=_number(form, "phasing") if "phasing" in form else None,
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
def queue(request: Request, visitor: TheVisitor, service: TheService) -> Response:
    """Show the visitor's own jobs, and of the others only that they are there."""
    own, queue = service.store.of_visitor(visitor.cookie), service.queue.now()
    return page(
        request,
        "queue.html",
        own=own,
        own_ids={job.id for job in own},
        running=queue.running,
        waiting=queue.waiting,
        smallest={
            job.id: _smallest_if_readable(service.folder_of(job)) for job in own if job.state == "done"
        },
        now=service.store.clock(),
    )


def _result_of_search(folder: Path, config: SynthesisConfig) -> dict[str, Any]:
    """Return what the page of a finished search shows, besides what every page of a result does."""
    smallest = _smallest(folder)
    altitudes = {altitude.orbit_height_km: altitude for altitude in job_folder.heights_done(folder)}
    miss, num_undecided = None, sum(len(altitude.undecided_indices) for altitude in altitudes.values())
    if smallest is not None:
        altitude = altitudes[smallest.orbit_height_km]
        miss = job_folder.nearest_miss(altitude, config.kind)
        num_undecided = len(altitude.undecided_indices)
    return {
        "designs": job_folder.stated_designs(folder),
        "smallest": smallest,
        "miss": miss,
        "num_undecided": num_undecided,
        "num_searched": num_designs_per_height(config),
    }


def _smallest(folder: Path) -> StatedDesign | None:
    """Return the design with the fewest satellites, or None. Of several, the lowest orbit."""
    return min(job_folder.stated_designs(folder), key=lambda design: design.num_sats, default=None)


def _smallest_if_readable(folder: Path) -> StatedDesign | None:
    """Return the same for the list of all jobs, which one damaged result must not stop."""
    try:
        return _smallest(folder)
    except (ValueError, KeyError, TypeError, OSError):
        logger.exception("the designs in %s cannot be read", folder)
        return None


def _number(form: dict[str, str], name: str) -> float:
    """Return a field of a form as a number. The service checks it against the search."""
    return checked_number(form.get(name, ""), name, -1_000_000, 1_000_000)
