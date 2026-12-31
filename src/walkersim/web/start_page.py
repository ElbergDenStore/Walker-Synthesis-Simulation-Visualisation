"""The first page: the questions, and the same search as text under "Advanced"."""

from collections.abc import Mapping
from dataclasses import asdict, replace
from types import MappingProxyType

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from walkersim.config import SmallestSearchConfig, preset_path
from walkersim.plotting.plain_words import TERMS
from walkersim.web import job_folder
from walkersim.web.about_band import about_band
from walkersim.web.choices import (
    ARRANGEMENT_CHOICES,
    EXAMPLES,
    HEIGHT_CHOICES,
    IN_VIEW_CHOICES,
    OWN,
    PLANES_CHOICES,
    VIEW_CHOICES,
)
from walkersim.web.configuration_text import AnyConfig, as_text, configuration_of
from walkersim.web.form import (
    Answers,
    answers_as_sent,
    answers_from,
    configuration_from,
    places_in,
    read_answers,
)
from walkersim.web.job_types import Job
from walkersim.web.latitude_bands import band_to_show
from walkersim.web.limits import (
    TOO_LONG_FORM,
    CheckedConfiguration,
    Refusal,
    TooBusy,
    check_configuration,
)
from walkersim.web.page_setup import Form, TheService, TheVisitor, job_of, page
from walkersim.web.places import COMMON_PLACES, OTHER_NAMES, places_by_group
from walkersim.web.service import Service
from walkersim.web.term_links import with_links

router = APIRouter(include_in_schema=False)

NOT_SHOWN = (
    "The questions above cannot say what this text says, so they show something else. Use the button below "
    "the text to run it."
)


@router.get("/")
def start(
    request: Request, service: TheService, preset: str = "", job: str = "", design_km: str = ""
) -> Response:
    """Show the questions, filled in with the example, a preset, or a job that is to be changed.

    With `design_km`, the text is the simulation of the smallest design that the job found at this orbit
    height.
    """
    places: tuple[str, ...] = ()
    if preset in EXAMPLES:
        text = preset_path(preset).read_text(encoding="utf-8")
    elif job:
        earlier = job_of(request, job)
        text, places = _text_of(service, earlier, design_km), earlier.request.places
    else:
        text, places = as_text(configuration_from(Answers())), Answers().places
    shown = _answers_in(configuration_of(text), places)
    return _start_page(
        request,
        service,
        shown or _answers_for(places),
        text,
        note="" if shown else NOT_SHOWN,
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
            text = as_text(configuration_from(answers))
            job = service.ask_with_answers(answers, visitor)
    except Refusal as refusal:
        is_text = form.get("use") == "text"
        return _start_page(
            request,
            service,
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
            checked = check_configuration(form.get("text", ""), service.settings)
            shown = _answers_in(checked.config, places)
            if shown is None:
                return JSONResponse({"note": NOT_SHOWN, "limit": _about_limit(checked, service)})
        else:
            shown = read_answers(form)
            checked = check_configuration(as_text(configuration_from(shown)), service.settings, TOO_LONG_FORM)
        if checked.has_plane_limit_of_site:  # the visitor's own answers, which have no limit
            shown = replace(shown, planes="any", most_planes=Answers().most_planes)
        return JSONResponse(
            {
                "answers": asdict(shown),
                "text": as_text(configuration_from(shown)),
                "note": "",
                "limit": _about_limit(checked, service),
                "about_band": _about(shown),
            }
        )
    except Refusal as refusal:
        return JSONResponse({"problem": str(refusal)})


def _about_limit(checked: CheckedConfiguration, service: Service) -> str:
    """Return, as HTML, what this website will not do of a search for lack of time, before it is asked for.
    Empty if it will do all."""
    minutes, said = f"{service.settings.max_minutes:g} minutes", []
    if checked.has_plane_limit_of_site:
        said.append(
            f"This is a large search. With every number of {TERMS.orbital_plane}s, it would not finish in "
            f"the {minutes} that a search may take here. So this website will look at up to "
            f"{checked.config.max_num_planes} {TERMS.orbital_plane}s."
        )
    if checked.is_too_long_to_finish:
        said.append(
            f"It is so large that it will probably not come to its end in {minutes}. You will then see what "
            f"is {TERMS.proven} until then: mostly a number of satellites that is enough, but not whether "
            f"fewer are, or not every choice with fewer {TERMS.plane}s."
        )
    return with_links(" ".join(said))


def _limit_of(answers: Answers, service: Service) -> str:
    """Return the same for the answers with which the page opens. Those that make no search have none."""
    try:
        text = as_text(configuration_from(answers))
        return _about_limit(check_configuration(text, service.settings), service)
    except Refusal:
        return ""


def _about(answers: Answers) -> list[str]:
    """Return what is said below the map, as HTML: the words of the field are links."""
    said = about_band(answers.places, (answers.south_deg, answers.north_deg), configuration_from(answers))
    return [with_links(text) for text in said]


def _start_page(
    request: Request,
    service: Service,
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
        limit=_limit_of(answers, service),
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
        planes_choices=PLANES_CHOICES,
        own=OWN,
        examples=EXAMPLES,
    )


def _text_of(service: Service, job: Job, design_km: str) -> str:
    """Return the simulation of a design of the job, or else the job's own configuration, without a limit of
    planes that only this website has set."""
    folder, request = service.folder_of(job), job.request
    designs = [
        one for one in job_folder.designs_in(folder, request) if f"{one.orbit_height_km:g}" == design_km
    ]
    if designs:
        smallest = min(designs, key=lambda design: design.num_sats)
        path = job_folder.configuration_of_design(folder, smallest)
        return as_text(configuration_of(path.read_text(encoding="utf-8")))
    if request.has_plane_limit_of_site:
        return as_text(replace(configuration_of(request.configuration), max_num_planes=None))
    return request.configuration


def _answers_in(config: AnyConfig, places: tuple[str, ...]) -> Answers | None:
    """Return the answers that say the same as a configuration, or None if the questions cannot."""
    return answers_from(config, places) if isinstance(config, SmallestSearchConfig) else None


def _answers_for(places: tuple[str, ...]) -> Answers:
    """Return the answers that the page opens with, for these places if there are any."""
    if not places:
        return Answers()
    south_deg, north_deg = band_to_show(places)
    return replace(Answers(), places=places, south_deg=south_deg, north_deg=north_deg)
