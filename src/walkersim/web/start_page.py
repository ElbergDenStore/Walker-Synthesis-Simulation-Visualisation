"""The first page: the questions, and the same search as text under "Advanced"."""

from collections.abc import Mapping
from dataclasses import asdict
from types import MappingProxyType

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from walkersim.config import SimulationConfig, SynthesisConfig, preset_names, preset_path
from walkersim.plotting.plain_words import TERMS
from walkersim.plotting.stated_search import smallest_of
from walkersim.web import job_folder
from walkersim.web.about_band import about_band
from walkersim.web.choices import (
    ARRANGEMENT_CHOICES,
    EXAMPLES,
    HEIGHT_CHOICES,
    IN_VIEW_CHOICES,
    OWN,
    VIEW_CHOICES,
)
from walkersim.web.configuration_text import as_text, configuration_of
from walkersim.web.form import (
    Answers,
    answers_as_sent,
    answers_from,
    configurations_of,
    places_in,
    read_answers,
)
from walkersim.web.job_types import Job
from walkersim.web.limits import WORDS_OF_THE_FORM, Refusal, TooBusy, check_configuration
from walkersim.web.page_setup import Form, TheService, TheVisitor, job_of, page
from walkersim.web.places import COMMON_PLACES, OTHER_NAMES, places_by_group
from walkersim.web.service import Service
from walkersim.web.term_links import with_links

router = APIRouter(include_in_schema=False)

NOT_SHOWN = (
    "The questions above cannot say what this text says, so they show something else. Use the button below "
    "the text to run it."
)
FIRST_OF_TWO = (
    f"This text is for {TERMS.walker_delta}s. The button above also searches {TERMS.walker_star}s, for which "
    'kind = "star", and gives you the smaller result. The button below runs this text alone.'
)


@router.get("/")
def start(
    request: Request, service: TheService, preset: str = "", job: str = "", design_km: str = ""
) -> Response:
    """Show the questions, filled in with the example, a preset, or a job that is to be changed.

    With `design_km`, the text is the simulation of the smallest design that the job found at this orbit
    height.
    """
    places, arrangement = (), ""
    if preset in (*preset_names(SimulationConfig), *preset_names(SynthesisConfig)):
        text = preset_path(preset).read_text(encoding="utf-8")
    elif job:
        earlier = job_of(request, job)
        text, places = _text_of_design(service, earlier, design_km), earlier.request.places
        arrangement = "both" if earlier.request.second_configuration else ""
    else:
        text, places = as_text(configurations_of(Answers())[0]), Answers().places
        arrangement = Answers().arrangement
    shown = _answers_in(configuration_of(text), places, arrangement)
    return _start_page(
        request,
        shown or Answers(),
        text,
        note=_note_on(shown),
        is_text_open=shown is None or bool(preset),
        is_example=not job,
    )


@router.post("/searches")
def ask(request: Request, form: Form, visitor: TheVisitor, service: TheService) -> Response:
    """Queue what the button stands for: the answers, or the text under "Advanced"."""
    text = form.get("text", "")
    try:
        if form.get("use") == "text":
            config = check_configuration(text, service.settings).config
            shown = _answers_in(config, places_in(form.get("places", "")))
            job = service.ask_with_text(text, visitor, shown.places if shown else ())
        else:
            answers = read_answers(form)
            text = as_text(configurations_of(answers)[0])
            job = service.ask_with_answers(answers, visitor)
    except Refusal as refusal:
        is_text = form.get("use") == "text"
        return _start_page(
            request,
            answers_as_sent(form),
            text,
            problem=str(refusal),
            note="Correct the text and run it again." if is_text else "",
            is_text_open=is_text,
            status=429 if isinstance(refusal, TooBusy) else 422,
            sent=form,
        )
    return RedirectResponse(f"/jobs/{job.id}", 303)


@router.post("/two-views")
def two_views(form: Form, service: TheService) -> JSONResponse:
    """Return the answers and the text so that they say the same. `changed` tells which was edited."""
    try:
        places = places_in(form.get("places", ""))
        if form.get("changed") == "text":
            config = check_configuration(form.get("text", ""), service.settings).config
            shown = _answers_in(config, places, form.get("arrangement", ""))
            note = _note_on(shown)
            if shown is None:
                return JSONResponse({"note": note})
            return JSONResponse({"answers": asdict(shown), "note": note, "about_band": _about(shown)})
        answers = read_answers(form)
        configs = configurations_of(answers)
        texts = [
            check_configuration(as_text(config), service.settings, WORDS_OF_THE_FORM).text
            for config in configs
        ]
        return JSONResponse(
            {
                "answers": asdict(answers),
                "text": texts[0],
                "note": _note_on(answers),
                "about_band": _about(answers),
            }
        )
    except Refusal as refusal:
        return JSONResponse({"problem": str(refusal)})


def _about(answers: Answers) -> list[str]:
    """Return what is said below the map, as HTML: the words of the field are links."""
    said = about_band(answers.places, (answers.south_deg, answers.north_deg), configurations_of(answers)[0])
    return [with_links(text) for text in said]


def _start_page(
    request: Request,
    answers: Answers,
    text: str,
    *,
    problem: str = "",
    note: str = "",
    is_text_open: bool = False,
    status: int = 200,
    sent: Mapping[str, str] = MappingProxyType({}),
    is_example: bool = False,
) -> Response:
    """Return the first page. `problem` is why the last request was refused, `note` is said about the text.

    After a refusal, `sent` holds the fields as they came, so that a wrong one is shown as it was typed. With
    `is_example`, nobody has chosen the place that is shown, and the first one that is chosen replaces it.
    """
    return page(
        request,
        "start.html",
        status,
        answers=answers,
        sent=sent,
        about_band=about_band(answers.places, (answers.south_deg, answers.north_deg)),
        is_example=is_example,
        text=text,
        problem=problem,
        note=note,
        is_text_open=is_text_open,
        place_groups=places_by_group(),
        other_names=OTHER_NAMES,
        common_places=COMMON_PLACES,
        view_choices=VIEW_CHOICES,
        in_view_choices=IN_VIEW_CHOICES,
        height_choices=HEIGHT_CHOICES,
        arrangement_choices=ARRANGEMENT_CHOICES,
        own=OWN,
        examples=EXAMPLES,
    )


def _text_of_design(service: Service, job: Job, design_km: str) -> str:
    """Return the simulation of a design of the job, or the job's own configuration if there is none."""
    folder = service.folder_of(job)
    designs = job_folder.stated_designs(folder)
    design = smallest_of(one for one in designs if f"{one.orbit_height_km:g}" == design_km)
    if design is None:
        return job.request.configuration
    path = job_folder.configuration_of_design(folder, design)
    return as_text(configuration_of(path.read_text(encoding="utf-8")))


def _answers_in(
    config: SynthesisConfig | SimulationConfig, places: tuple[str, ...], arrangement: str = ""
) -> Answers | None:
    """Return the answers that say the same as a configuration, or None if the questions cannot. With
    `arrangement` "both" they also ask for the other kind of constellation, if they can."""
    return answers_from(config, places, arrangement) if isinstance(config, SynthesisConfig) else None


def _note_on(shown: Answers | None) -> str:
    """Return what has to be said about the text, given the answers that say the same."""
    if shown is None:
        return NOT_SHOWN
    return FIRST_OF_TWO if len(configurations_of(shown)) == 2 else ""
