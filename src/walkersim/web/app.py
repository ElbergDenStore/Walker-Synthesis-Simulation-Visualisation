"""The pages of the website: which address shows what. All work is done in service.py.

| Address | Page |
|---|---|
| `/` | the questions, and the configuration under "Advanced" |
| `/jobs/<id>` | one job: its place in the queue, its progress, its result |
| `/queue` | the visitor's own jobs, and the queue without anybody's configuration |
| `/settings` | what every setting of a configuration means |
| `/scripts` | how to use the JSON interface (api.py) |
"""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as AnyHTTPException

from walkersim.config import SynthesisConfig, preset_names, preset_path
from walkersim.web import api, field_notes, job_folder
from walkersim.web.configuration_text import as_text
from walkersim.web.form import (
    HEIGHT_CHOICES,
    OWN,
    VIEW_CHOICES,
    Answers,
    answers_from,
    configurations_of,
    read_answers,
)
from walkersim.web.job_commands import commands_of
from walkersim.web.jobs import DesignChoice, Job
from walkersim.web.limits import Refusal, TooBusy, check_configuration, num_designs_per_height
from walkersim.web.page_setup import HERE, make_guard, make_templates, read_form, visitor_of
from walkersim.web.places import all_places
from walkersim.web.service import Service
from walkersim.web.settings import ServerSettings
from walkersim.web.wording import configuration_of
from walkersim.web.world_map import land_path

logger = logging.getLogger(__name__)

Form = Annotated[dict[str, str], Depends(read_form)]
Visitor = Annotated[str, Depends(visitor_of)]


def create_app(data_folder: Path, settings: ServerSettings) -> FastAPI:
    """Return the website. Its workers run from the start of the server to its end."""
    service = Service(data_folder, settings)
    templates = make_templates()

    @asynccontextmanager
    async def while_running(app: FastAPI) -> AsyncIterator[None]:
        service.workers.start()
        yield
        service.workers.stop()

    # FastAPI's own pages about the interface load their scripts from another host; /scripts replaces them.
    app = FastAPI(
        title="Walker constellations",
        lifespan=while_running,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.service = service
    app.middleware("http")(make_guard(settings.max_text_bytes))
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    app.include_router(api.make_router(service))

    def page(request: Request, name: str, status: int = 200, **content: Any) -> Response:
        return templates.TemplateResponse(request, name, content, status_code=status)

    def job_named(job_id: str) -> Job:
        job = service.store.get(job_id)
        if job is None:
            raise HTTPException(404, "There is no such job. Old results are deleted after a while.")
        return job

    def start_page(
        request: Request, answers: Answers, text: str, problem: str = "", status: int = 200
    ) -> Response:
        return page(
            request,
            "start.html",
            status,
            answers=answers,
            text=text,
            problem=problem,
            is_shown_by_form=_form_shows(text),
            places=all_places(),
            land=land_path(),
            view_choices=VIEW_CHOICES,
            height_choices=HEIGHT_CHOICES,
            own=OWN,
            presets=preset_names(),
        )

    @app.get("/", include_in_schema=False)
    def start(request: Request, preset: str = "", job: str = "", design_km: str = "") -> Response:
        """Show the questions, filled in with the example, a preset, or a job that is to be changed."""
        text, place = as_text(configurations_of(Answers())[0]), Answers().place
        if preset in preset_names():
            text, place = preset_path(preset).read_text(encoding="utf-8"), ""
        elif job:
            earlier = job_named(job)
            text, place = earlier.request.configuration, earlier.request.place or ""
            simulation = job_folder.file_named(
                service.folder_of(earlier), f"result/designs/{design_km}km.toml"
            )
            if simulation is not None:
                text = as_text(configuration_of(simulation.read_text(encoding="utf-8")))
        config = configuration_of(text)
        answers = answers_from(config, place) if isinstance(config, SynthesisConfig) else None
        return start_page(request, answers or Answers(), text)

    @app.post("/searches", include_in_schema=False)
    def ask(request: Request, form: Form, visitor: Visitor) -> Response:
        """Queue what the button stands for: the answers, or the text under "Advanced"."""
        text = form.get("text", "")
        answers = Answers()
        try:
            if form.get("use") == "text":
                config = check_configuration(text, settings).config
                shown = answers_from(config, form.get("place", "")) if _is_search(config) else None
                jobs = [service.ask_with_text(text, visitor, shown.place if shown else None)]
            else:
                answers = read_answers(form)
                text = as_text(configurations_of(answers)[0])
                jobs = service.ask_with_answers(answers, visitor)
        except Refusal as refusal:
            answers = _as_typed(form)
            return start_page(request, answers, text, str(refusal), _status_of(refusal))
        return RedirectResponse(f"/jobs/{jobs[0].id}" if len(jobs) == 1 else "/queue", 303)

    @app.post("/two-views", include_in_schema=False)
    def two_views(form: Form) -> JSONResponse:
        """Return the form and the text so that they say the same. `changed` tells which of them was edited."""
        try:
            if form.get("changed") != "text":
                answers = read_answers(form)
                checked = [
                    check_configuration(as_text(config), settings) for config in configurations_of(answers)
                ]
                return JSONResponse(
                    {"answers": asdict(answers), "text": checked[0].text, "note": _note_on_both(checked)}
                )
            config = check_configuration(form.get("text", ""), settings).config
        except Refusal as refusal:
            return JSONResponse({"problem": str(refusal)})
        shown = answers_from(config, form.get("place", "")) if _is_search(config) else None
        if shown is None:
            return JSONResponse({"note": NOT_SHOWN_BY_FORM})
        return JSONResponse({"answers": asdict(shown), "note": ""})

    @app.get("/jobs/{job_id}", include_in_schema=False)
    def show_job(request: Request, job_id: str, visitor: Visitor) -> Response:
        """Show a job. Whoever has its address can see it; only those who asked for it can cancel it."""
        job = job_named(job_id)
        folder = service.folder_of(job)
        config = configuration_of(job.request.configuration)
        content = {
            "job": job,
            "config": config,
            "is_own": service.store.is_wanted_by(job.id, visitor),
            "outlook": service.outlook(job) if job.state == "queued" else None,
            "usual_duration_s": service.usual_duration_s(job),
            "elapsed_s": (job.finished_at or service.store.clock()) - (job.started_at or job.created_at),
            "doing": service.workers.doing.get(job.id, "Starting"),
            "heights": job_folder.heights_done(folder) if job.request.kind == "search" else (),
            "pictures": job_folder.pictures_of(folder),
            "commands": commands_of(job.request),
            "printed": job_folder.printed_by(folder),
        }
        if not job.is_over or job.state != "done":
            return page(request, "job.html", **content)
        content["files"] = job_folder.files_of(folder)
        if job.request.kind == "search":
            content |= _result_of_search(folder, config)
        elif job.request.kind == "simulation":
            summary = json.loads((folder / "result/summary.json").read_text(encoding="utf-8"))
            content["summary"] = summary["summary"]
        return page(request, f"{job.request.kind}.html", **content)

    @app.post("/jobs/{job_id}/cancel", include_in_schema=False)
    def cancel(job_id: str, visitor: Visitor) -> Response:
        service.store.withdraw(job_named(job_id).id, visitor)
        return RedirectResponse("/queue", 303)

    @app.post("/jobs/{job_id}/simulate", include_in_schema=False)
    def simulate(job_id: str, form: Form, visitor: Visitor) -> Response:
        height_km = _numbers(form, "orbit_height_km")[0]
        job = service.ask_simulation(job_named(job_id), height_km, visitor)
        return RedirectResponse(f"/jobs/{job.id}", 303)

    @app.post("/jobs/{job_id}/explain", include_in_schema=False)
    def explain(job_id: str, form: Form, visitor: Visitor) -> Response:
        height_km, tilt_deg = _numbers(form, "orbit_height_km", "inclination_deg")
        num_planes, sats_per_plane = _numbers(form, "num_planes", "sats_per_plane")
        phasing = _numbers(form, "phasing")[0] if form.get("phasing") else None
        design = DesignChoice(height_km, int(num_planes), int(sats_per_plane), tilt_deg, phasing)
        job = service.ask_explanation(job_named(job_id), design, visitor)
        return RedirectResponse(f"/jobs/{job.id}", 303)

    @app.get("/jobs/{job_id}/files/{name:path}", include_in_schema=False)
    def download(job_id: str, name: str) -> Response:
        """Send one file of a result. A picture is shown; everything else is saved."""
        path = job_folder.file_named(service.folder_of(job_named(job_id)), name)
        if path is None:
            raise HTTPException(404, "There is no such file.")
        if path.suffix == ".png":
            return FileResponse(path, media_type="image/png")
        return FileResponse(path, media_type="application/octet-stream", filename=path.name)

    @app.get("/queue", include_in_schema=False)
    def queue(request: Request, visitor: Visitor) -> Response:
        own = service.store.of_visitor(visitor)
        return page(
            request,
            "queue.html",
            own=own,
            own_ids={job.id for job in own},
            running=service.store.running(),
            waiting=service.store.waiting(),
            smallest={job.id: _smallest(service.folder_of(job)) for job in own if job.state == "done"},
            now=service.store.clock(),
        )

    @app.get("/settings", include_in_schema=False)
    def all_settings(request: Request) -> Response:
        return page(request, "settings.html", notes=field_notes.all_notes())

    @app.get("/scripts", include_in_schema=False)
    def scripts(request: Request) -> Response:
        return page(request, "scripts.html", paths=app.openapi()["paths"], address=str(request.base_url))

    @app.get("/robots.txt", include_in_schema=False)
    def robots() -> Response:
        return PlainTextResponse("User-agent: *\nDisallow: /jobs/\nDisallow: /queue\n")

    @app.exception_handler(Refusal)
    async def refused(request: Request, refusal: Refusal) -> Response:
        return problem_page(request, str(refusal), _status_of(refusal))

    @app.exception_handler(AnyHTTPException)
    async def not_there(request: Request, error: AnyHTTPException) -> Response:
        return problem_page(request, str(error.detail), error.status_code)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> Response:
        # The server writes the traceback to its log; the visitor learns nothing about the inside.
        return problem_page(request, "Something went wrong on this server. It is not your fault.", 500)

    def problem_page(request: Request, problem: str, status: int) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"error": problem}, status)
        return page(request, "problem.html", status, problem=problem)

    return app


NOT_SHOWN_BY_FORM = (
    "The questions above cannot show everything in this text. Use the button below the text to run it."
)


def _is_search(config: object) -> bool:
    return isinstance(config, SynthesisConfig)


def _form_shows(text: str) -> bool:
    """Return whether the questions can express the text. Text with a mistake counts as shown: the message
    about the mistake is enough."""
    try:
        config = configuration_of(text)
    except (ValueError, ArithmeticError):
        return True
    return _is_search(config) and answers_from(config) is not None


def _note_on_both(checked: list) -> str:
    if len(checked) == 1:
        return ""
    return "This is the first of two searches. The second has kind = \"star\" and rings over the poles."


def _as_typed(form: dict[str, str]) -> Answers:
    """Return the answers to show again beside a message, or the example if they cannot be read."""
    try:
        return read_answers(form)
    except Refusal:
        return Answers()


def _status_of(refusal: Refusal) -> int:
    return 429 if isinstance(refusal, TooBusy) else 422


def _numbers(form: dict[str, str], *names: str) -> list[float]:
    try:
        return [float(form.get(name, "")) for name in names]
    except ValueError as error:
        raise Refusal(f"Give a number for {' and '.join(names)}.") from error


def _smallest(folder: Path) -> Any:
    """Return the design with the fewest satellites, or None. Of several, the lowest orbit."""
    return min(job_folder.stated_designs(folder), key=lambda design: design.num_sats, default=None)


def _result_of_search(folder: Path, config: SynthesisConfig) -> dict[str, Any]:
    """Return what the page of a finished search shows."""
    designs = job_folder.stated_designs(folder)
    smallest = _smallest(folder)
    miss = None
    if smallest is not None:
        altitudes = {altitude.orbit_height_km: altitude for altitude in job_folder.heights_done(folder)}
        miss = job_folder.nearest_miss(altitudes[smallest.orbit_height_km], config.kind)
    return {
        "designs": designs,
        "smallest": smallest,
        "miss": miss,
        "num_searched": num_designs_per_height(config),
    }
