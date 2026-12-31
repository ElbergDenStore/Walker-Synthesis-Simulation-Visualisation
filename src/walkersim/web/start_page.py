"""The first page: the questions, and the same search as text under "Advanced"."""

from collections.abc import Mapping
from dataclasses import asdict
from types import MappingProxyType

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from walkersim.config import SimulationConfig, SynthesisConfig, preset_names, preset_path
from walkersim.web import job_folder
from walkersim.web.configuration_text import as_text
from walkersim.web.form import (
    HEIGHT_CHOICES,
    OWN,
    VIEW_CHOICES,
    Answers,
    answers_as_sent,
    answers_from,
    configurations_of,
    read_answers,
)
from walkersim.web.job_types import Job
from walkersim.web.limits import Refusal, TooBusy, check_configuration
from walkersim.web.page_setup import Form, TheService, TheVisitor, job_of, page
from walkersim.web.places import all_places
from walkersim.web.service import Service
from walkersim.web.wording import configuration_of
from walkersim.web.world_map import land_path

router = APIRouter(include_in_schema=False)

NOT_SHOWN = "The questions above cannot show all of this text. Use the button below the text to run it."
FIRST_OF_TWO = 'This is the first of two searches. The second has kind = "star" and rings over the poles.'


@router.get("/")
def start(
    request: Request, service: TheService, preset: str = "", job: str = "", design_km: str = ""
) -> Response:
    """Show the questions, filled in with the example, a preset, or a job that is to be changed.

    With `design_km`, the text is the simulation of the design that the job found at this orbit height.
    """
    place = ""
    if preset in preset_names():
        text = preset_path(preset).read_text(encoding="utf-8")
    elif job:
        earlier = job_of(request, job)
        text, place = _text_of_design(service, earlier, design_km), earlier.request.place or ""
    else:
        text, place = as_text(configurations_of(Answers())[0]), Answers().place
    shown = _answers_in(configuration_of(text), place)
    return _start_page(request, shown or Answers(), text, note="" if shown else NOT_SHOWN)


@router.post("/searches")
def ask(request: Request, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue what the button stands for: the answers, or the text under "Advanced"."""
    text = form.get("text", "")
    try:
        if form.get("use") == "text":
            config = check_configuration(text, service.settings).config
            shown = _answers_in(config, form.get("place", ""))
            jobs = [service.ask_with_text(text, visitor, shown.place or None if shown else None)]
        else:
            answers = read_answers(form)
            text = as_text(configurations_of(answers)[0])
            jobs = service.ask_with_answers(answers, visitor)
    except Refusal as refusal:
        status = 429 if isinstance(refusal, TooBusy) else 422
        note = "Correct the text and run it again." if form.get("use") == "text" else ""
        return _start_page(request, answers_as_sent(form), text, str(refusal), note, status, sent=form)
    return RedirectResponse(f"/jobs/{jobs[0].id}" if len(jobs) == 1 else "/queue", 303)


@router.post("/two-views")
def two_views(form: Form, service: TheService) -> JSONResponse:
    """Return the answers and the text so that they say the same. `changed` tells which was edited."""
    try:
        if form.get("changed") == "text":
            config = check_configuration(form.get("text", ""), service.settings).config
            shown = _answers_in(config, form.get("place", ""))
            return JSONResponse({"answers": asdict(shown), "note": ""} if shown else {"note": NOT_SHOWN})
        answers = read_answers(form)
        texts = [
            check_configuration(as_text(config), service.settings).text
            for config in configurations_of(answers)
        ]
        note = FIRST_OF_TWO if len(texts) == 2 else ""
        return JSONResponse({"answers": asdict(answers), "text": texts[0], "note": note})
    except Refusal as refusal:
        return JSONResponse({"problem": str(refusal)})


def _start_page(
    request: Request,
    answers: Answers,
    text: str,
    problem: str = "",
    note: str = "",
    status: int = 200,
    sent: Mapping[str, str] = MappingProxyType({}),
) -> Response:
    """Return the first page. `problem` is why the last request was refused, `note` is said about the text.

    After a refusal, `sent` holds the fields as they came, so that a wrong one is shown as it was typed.
    """
    return page(
        request,
        "start.html",
        status,
        answers=answers,
        sent=sent,
        text=text,
        problem=problem,
        note=note,
        places=all_places(),
        land=land_path(),
        view_choices=VIEW_CHOICES,
        height_choices=HEIGHT_CHOICES,
        own=OWN,
        presets=preset_names(),
    )


def _text_of_design(service: Service, job: Job, design_km: str) -> str:
    """Return the simulation of a design of the job, or the job's own configuration if there is none."""
    name = f"result/designs/{design_km}km.toml"
    path = job_folder.file_named(service.folder_of(job), name)
    if path is None:
        return job.request.configuration
    return as_text(configuration_of(path.read_text(encoding="utf-8")))


def _answers_in(config: SynthesisConfig | SimulationConfig, place: str) -> Answers | None:
    """Return the answers that say the same as a configuration, or None if the questions cannot."""
    return answers_from(config, place) if isinstance(config, SynthesisConfig) else None
