"""The application: puts the pages, the JSON interface and the workers together.

| Address | Page | File |
|---|---|---|
| `/` | the questions, and the configuration under "Advanced" | start_page.py |
| `/jobs/<id>` | one job: its place in the queue, its progress, its result | job_pages.py |
| `/queue` | the visitor's own jobs, and the queue without anybody's configuration | job_pages.py |
| `/settings` | what every setting of a configuration means | here |
| `/scripts`, `/api/...` | the JSON interface and how to use it | here, api.py |
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from walkersim.web import api, field_notes, job_pages, start_page
from walkersim.web.limits import Refusal, TooBusy
from walkersim.web.page_setup import HERE, make_guard, make_templates, page
from walkersim.web.service import Service
from walkersim.web.settings import ServerSettings

router = APIRouter(include_in_schema=False)


def create_app(data_folder: Path, settings: ServerSettings) -> FastAPI:
    """Return the website. Its workers run from the start of the server to its end."""
    # FastAPI's own pages about the interface load scripts from another host; /scripts replaces them.
    app = FastAPI(
        title="Walker constellations",
        lifespan=_with_workers,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.service = Service(data_folder, settings)
    app.state.templates = make_templates()
    app.middleware("http")(make_guard(settings.max_text_bytes))
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    for part in (start_page.router, job_pages.router, api.router, router):
        app.include_router(part)
    app.add_exception_handler(Refusal, _refused)
    app.add_exception_handler(HTTPException, _not_there)
    app.add_exception_handler(Exception, _unexpected)
    return app


@asynccontextmanager
async def _with_workers(app: FastAPI) -> AsyncIterator[None]:
    app.state.service.workers.start()
    yield
    app.state.service.workers.stop()


@router.get("/settings")
def all_settings(request: Request) -> Response:
    """Show what can stand in a configuration."""
    return page(request, "settings.html", notes=field_notes.all_notes())


@router.get("/scripts")
def scripts(request: Request) -> Response:
    """Show how to use the JSON interface."""
    paths = request.app.openapi()["paths"]
    return page(request, "scripts.html", paths=paths, address=str(request.base_url))


@router.get("/robots.txt")
def robots() -> Response:
    """Ask search engines to leave the results alone."""
    return PlainTextResponse("User-agent: *\nDisallow: /jobs/\nDisallow: /queue\n")


async def _refused(request: Request, refusal: Refusal) -> Response:
    return _problem(request, str(refusal), 429 if isinstance(refusal, TooBusy) else 422)


async def _not_there(request: Request, error: HTTPException) -> Response:
    return _problem(request, str(error.detail), error.status_code)


async def _unexpected(request: Request, error: Exception) -> Response:
    """Tell the visitor nothing about the inside. The traceback is in the log of the server."""
    return _problem(request, "Something went wrong on this server. It is not your fault.", 500)


def _problem(request: Request, problem: str, status: int) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": problem}, status)
    return page(request, "problem.html", status, problem=problem)
