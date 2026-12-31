"""The website for scripts: the same jobs as JSON. The page /scripts shows how to use it."""

from dataclasses import asdict
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from walkersim.synthesis.best_elevation.result_files import BestElevationResult
from walkersim.synthesis.smallest.result_files import SmallestSearchResult
from walkersim.web import job_folder
from walkersim.web.configuration_text import satellites_needed
from walkersim.web.job_types import DesignChoice, Job
from walkersim.web.page_setup import TheJob, TheService, TheVisitor
from walkersim.web.places import all_places
from walkersim.web.service import Service, phasing_of

router = APIRouter(prefix="/api")


class NewJob(BaseModel):
    """A search or a simulation."""

    configuration: str
    """The text of a configuration file. For a search, `min_satellites_in_view` in it says how many satellites
    every place needs at once."""
    places: list[str] = []
    """For a search, names as `/api/places` lists them. Their band goes before `latitude_range_deg`."""


class NewSimulation(BaseModel):
    """A day with a design that a search found."""

    orbit_height_km: float
    num_planes: int | None = None
    """Which of the designs at this orbit height, by its number of planes. Without it, the one with the fewest
    satellites, or with the highest elevation if their number was given."""


class NewBestElevation(BaseModel):
    """The other question about the region of a search: how good can so many satellites be?"""

    num_sats: int


class NewSmallest(BaseModel):
    """The other question about the region of a search: how many satellites does it take?"""

    min_elevation_deg: float


class NewExplanation(BaseModel):
    """A design of a search, to learn why it does not cover the region."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    kind: Literal["delta", "star", ""] = ""
    """Without it, a design with a phasing is a Delta and one without is a Star."""
    phasing: float | None = None
    plane_spacing_deg: float | None = None
    """Of a Star, between neighbouring planes, as the designs of the search give it. Not after a grid
    search."""


@router.post("/jobs", status_code=201)
def queue_a_job(new: NewJob, visitor: TheVisitor, service: TheService) -> dict[str, Any]:
    """Queue a search or a simulation, a search also for a list of places. An equal job that exists already is
    returned instead."""
    if new.places:
        job = service.ask_with_places(new.configuration, "\n".join(new.places), visitor)
    else:
        job = service.ask_with_text(new.configuration, visitor)
    return _describe(service, job)


@router.get("/places")
def list_the_places() -> list[dict[str, Any]]:
    """Return the places that a search can name, each with its southern and its northern edge."""
    return [
        {"name": place.name, "south_deg": place.south_deg, "north_deg": place.north_deg}
        for place in all_places().values()
    ]


@router.get("/jobs/{job_id}")
def look_at_a_job(job: TheJob, service: TheService) -> dict[str, Any]:
    """Return the state of a job, its designs and the addresses of its files."""
    return _describe(service, job)


@router.delete("/jobs/{job_id}")
def cancel_a_job(job: TheJob, visitor: TheVisitor, service: TheService) -> dict[str, Any]:
    """Cancel a job of your own that has not finished."""
    return _describe(service, service.cancel(job, visitor))


@router.post("/jobs/{job_id}/simulations", status_code=201)
def simulate_a_design(
    job: TheJob, new: NewSimulation, visitor: TheVisitor, service: TheService
) -> dict[str, Any]:
    """Queue a simulation of a design that a search found."""
    return _describe(service, service.ask_simulation(job, new.orbit_height_km, visitor, new.num_planes))


@router.post("/jobs/{job_id}/best-elevation", status_code=201)
def ask_how_good_so_many_are(
    job: TheJob, new: NewBestElevation, visitor: TheVisitor, service: TheService
) -> dict[str, Any]:
    """Queue the search for the highest elevation that so many satellites guarantee, with all other settings
    of a search that was made before."""
    return _describe(service, service.ask_best_elevation(job, new.num_sats, visitor))


@router.post("/jobs/{job_id}/smallest", status_code=201)
def ask_how_many_it_takes(
    job: TheJob, new: NewSmallest, visitor: TheVisitor, service: TheService
) -> dict[str, Any]:
    """Queue the search for the fewest satellites for a minimum elevation, with all other settings of a search
    that was made before."""
    return _describe(service, service.ask_smallest(job, new.min_elevation_deg, visitor))


@router.post("/jobs/{job_id}/explanations", status_code=201)
def explain_a_design(
    job: TheJob, new: NewExplanation, visitor: TheVisitor, service: TheService
) -> dict[str, Any]:
    """Queue the question why a design does not cover the region of a search."""
    design = DesignChoice(
        orbit_height_km=new.orbit_height_km,
        num_planes=new.num_planes,
        sats_per_plane=new.sats_per_plane,
        inclination_deg=new.inclination_deg,
        phasing=phasing_of(new.kind, new.num_planes, new.phasing),
        plane_spacing_deg=new.plane_spacing_deg,
    )
    return _describe(service, service.ask_explanation(job, design, visitor))


@router.post("/jobs/{job_id}/more-planes", status_code=201)
def search_with_more_planes(job: TheJob, visitor: TheVisitor, service: TheService) -> dict[str, Any]:
    """Queue a search again with a larger limit of orbital planes, or without one, as far as this website
    takes it."""
    return _describe(service, service.ask_with_more_planes(job, visitor))


@router.post("/jobs/{job_id}/figures", status_code=201)
def draw_the_figures(job: TheJob, visitor: TheVisitor, service: TheService) -> dict[str, Any]:
    """Queue every figure of a simulation, or of a day with the smallest design of a search."""
    return _describe(service, service.ask_figures(job, visitor))


@router.post("/jobs/{job_id}/nearest-miss", status_code=201)
def find_the_nearest_miss(job: TheJob, visitor: TheVisitor, service: TheService) -> dict[str, Any]:
    """Queue the question which smaller design comes closest to being enough, and where it leaves a gap."""
    return _describe(service, service.ask_nearest_miss(job, visitor))


@router.get("/queue")
def look_at_the_queue(service: TheService) -> dict[str, Any]:
    """Return how many jobs run and wait, without saying whose they are."""
    queue = service.queue.now()
    return {"num_running": len(queue.running), "num_waiting": len(queue.waiting)}


def _describe(service: Service, job: Job) -> dict[str, Any]:
    folder = service.folder_of(job)
    is_known = not job.request.is_outdated
    search = job_folder.search_in(folder, job.request) if is_known else None
    is_best_elevation = isinstance(search, BestElevationResult)
    designs = job_folder.designs_in(folder, job.request) if is_known and not is_best_elevation else []
    return {
        "id": job.id,
        "kind": job.request.kind,
        "state": job.state,
        "message": job.message,
        "configuration": job.request.configuration,
        "has_plane_limit_of_site": job.request.has_plane_limit_of_site,
        "places": job.request.places,
        "min_satellites_in_view": satellites_needed(job.request) if is_known else None,
        "page": f"/jobs/{job.id}",
        "queue": asdict(service.queue.now().outlook(job)) if job.state == "queued" else None,
        "answer_is": search.answer_is if isinstance(search, SmallestSearchResult) else None,
        "progress": _progress(search)
        if isinstance(search, SmallestSearchResult | BestElevationResult)
        else None,
        "designs": _rated_designs(search) if is_best_elevation else [asdict(design) for design in designs],
        "files": [f"/jobs/{job.id}/files/{name}" for name in job_folder.files_of(folder)],
    }


def _rated_designs(search: BestElevationResult) -> list[dict[str, Any]]:
    """Return the best designs of so many satellites, with the elevation that each guarantees and the one that
    is proven to be out of reach with as few planes; None if that is not settled."""
    return [
        {
            "min_elevation_deg": rated.min_elevation_deg,
            "none_reaches_deg": height.none_reaches_deg(rated.design.num_planes)
            if height.planes_settled is None or rated.design.num_planes <= height.planes_settled
            else None,
            **asdict(rated.design),
        }
        for height in search.heights
        for rated in height.designs
    ]


def _progress(search: SmallestSearchResult | BestElevationResult) -> dict[str, Any]:
    """Return how far a search is, or was when its time was over: up to which size nothing is enough, or up to
    how many planes everything is settled (None: all)."""
    return {
        "is_finished": search.is_finished,
        "heights": [
            {
                "orbit_height_km": height.orbit_height_km,
                "kind": kind.kind,
                "is_finished": kind.is_finished,
                **(
                    {"planes_settled": kind.answer.planes_settled}
                    if isinstance(search, BestElevationResult)
                    else {"searched_to": kind.searched_to}
                ),
            }
            for height in search.heights
            for kind in height.kinds
        ],
    }
