"""The website for scripts: the same jobs as JSON. The page /scripts shows how to use it."""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from walkersim.web import job_folder
from walkersim.web.jobs import DesignChoice, Job
from walkersim.web.page_setup import visitor_of
from walkersim.web.service import Service

Visitor = Annotated[str, Depends(visitor_of)]


class NewJob(BaseModel):
    """A search or a simulation."""

    configuration: str
    """The text of a configuration file."""


class NewSimulation(BaseModel):
    """A day with the design that a search found at one orbit height."""

    orbit_height_km: float


class NewExplanation(BaseModel):
    """A design of a search, to learn why it does not cover the region."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float | None = None


def make_router(service: Service) -> APIRouter:
    """Return the addresses that begin with /api."""
    router = APIRouter(prefix="/api")

    def job_named(job_id: str) -> Job:
        job = service.store.get(job_id)
        if job is None:
            raise HTTPException(404, "There is no such job.")
        return job

    def describe(job: Job) -> dict[str, Any]:
        folder = service.folder_of(job)
        description = {
            "id": job.id,
            "kind": job.request.kind,
            "state": job.state,
            "message": job.message,
            "configuration": job.request.configuration,
            "page": f"/jobs/{job.id}",
            "designs": [asdict(design) for design in job_folder.stated_designs(folder)],
            "files": [f"/jobs/{job.id}/files/{name}" for name in job_folder.files_of(folder)],
        }
        if job.state == "queued":
            description["queue"] = asdict(service.outlook(job))
        if job.request.kind == "search":
            description["num_heights_done"] = len(job_folder.heights_done(folder))
        return description

    @router.post("/jobs", status_code=201)
    def queue_a_job(new: NewJob, visitor: Visitor) -> dict[str, Any]:
        """Queue a search or a simulation. An equal job that exists already is returned instead."""
        return describe(service.ask_with_text(new.configuration, visitor))

    @router.get("/jobs/{job_id}")
    def look_at_a_job(job_id: str) -> dict[str, Any]:
        """Return the state of a job, its designs and the addresses of its files."""
        return describe(job_named(job_id))

    @router.delete("/jobs/{job_id}")
    def cancel_a_job(job_id: str, visitor: Visitor) -> dict[str, Any]:
        """Cancel a job of your own that has not finished."""
        service.store.withdraw(job_named(job_id).id, visitor)
        return describe(job_named(job_id))

    @router.post("/jobs/{job_id}/simulations", status_code=201)
    def simulate_a_design(job_id: str, new: NewSimulation, visitor: Visitor) -> dict[str, Any]:
        """Queue a simulation of the design that a finished search found at one orbit height."""
        return describe(service.ask_simulation(job_named(job_id), new.orbit_height_km, visitor))

    @router.post("/jobs/{job_id}/explanations", status_code=201)
    def explain_a_design(job_id: str, new: NewExplanation, visitor: Visitor) -> dict[str, Any]:
        """Queue the question why a design does not cover the region of a search."""
        return describe(service.ask_explanation(job_named(job_id), DesignChoice(**dict(new)), visitor))

    @router.get("/queue")
    def look_at_the_queue() -> dict[str, Any]:
        """Return how many jobs run and wait, without saying whose they are."""
        return {"num_running": len(service.store.running()), "num_waiting": len(service.store.waiting())}

    return router
