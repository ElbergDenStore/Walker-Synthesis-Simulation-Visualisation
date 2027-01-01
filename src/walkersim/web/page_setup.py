"""What every page and every answer has in common: templates, the visitor's cookie, and what browsers are
told.

This is the place for everything about HTTP that is not about satellites.
"""

import re
import secrets
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qsl, urlsplit

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from walkersim.angle_text import full_angle
from walkersim.plotting import plain_words
from walkersim.synthesis.evaluation import margin_text
from walkersim.web import drawings, latitude_bands, orbital_mechanics, wording
from walkersim.web.about_band import about_other_side
from walkersim.web.job_commands import files_to_write
from walkersim.web.job_types import Job, Visitor
from walkersim.web.real_orbits import ABOUT_NO_ROOM, NO_ROOM
from walkersim.web.service import Service
from walkersim.web.settings import ServerSettings
from walkersim.web.term_links import with_links
from walkersim.web.titles import title_of
from walkersim.web.world_map import land_path

HERE = Path(__file__).parent
SITE_NAME = "Optimal Walker Constellation Synthesis"
PAPER_TITLE = "Optimal Regional LEO Walker NTN Constellation Synthesis"
COOKIE = "visitor"
COOKIE_LIFETIME_S = 365 * 86_400
COOKIE_PATTERN = re.compile(r"[A-Za-z0-9_-]{22}")
FORM_OVERHEAD = 4
"""A request can be this many times as long as the longest configuration: a form writes some letters as three,
and has other fields beside it."""
MOST_FIELDS = 1000
"""More than any page has: all places could be chosen at once, and each is a field."""
OWN_PAGES = ("/jobs/", "/queue", "/api/")
"""What stands under these addresses is for one visitor, or for those who were given the address."""

READING = ("GET", "HEAD")

SECURITY_HEADERS = {
    # Scripts, styles and pictures from this server only, and none written into a page. So even a text that
    # was shown without escaping could not run anything or call another host.
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    # Not "no-referrer": browsers would then no longer say from which website a form comes (`_problem_with`).
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
}


def make_templates(settings: ServerSettings) -> Jinja2Templates:
    """Return the templates. Every value in them is escaped, and a misspelt name is an error."""
    environment = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.globals["words"] = wording
    environment.globals["latitude_bands"] = latitude_bands
    environment.globals["about_other_side"] = about_other_side
    environment.globals["land_path"] = land_path
    environment.globals["title_of"] = title_of
    environment.globals["site_name"] = SITE_NAME
    environment.globals["repository_address"] = settings.repository_address
    environment.globals["paper_title"] = PAPER_TITLE
    environment.globals["paper_address"] = settings.paper_address
    environment.globals["plain"] = plain_words
    environment.globals["t"] = plain_words.TERMS
    environment.globals["mechanics"] = orbital_mechanics
    environment.globals["geometry"] = drawings
    environment.globals["files_to_write"] = files_to_write
    environment.globals["no_room"] = NO_ROOM
    environment.globals["about_no_room_said"] = ABOUT_NO_ROOM
    environment.filters["angle"] = full_angle
    environment.filters["margin"] = margin_text
    environment.filters["with_links"] = with_links
    return Jinja2Templates(env=environment)


def page(request: Request, name: str, status: int = 200, **content: Any) -> Response:
    """Return a page made from a template."""
    return request.app.state.templates.TemplateResponse(request, name, content, status_code=status)


async def read_form(request: Request) -> dict[str, str]:
    """Return the fields of a form that a page sent. A field that comes several times, as the chosen places
    do, has its values on lines of their own."""
    body = (await request.body()).decode("utf-8", "replace")
    try:
        sent = parse_qsl(body, keep_blank_values=True, max_num_fields=MOST_FIELDS)
    except ValueError:
        return {}
    fields: dict[str, str] = {}
    for name, value in sent:
        fields[name] = f"{fields[name]}\n{value}" if name in fields else value
    return fields


def visitor_of(request: Request) -> Visitor:
    """Return who asks. `guard` has thought of a cookie for everybody without; they are given it if this
    request changes something, because only then do they have to be recognised."""
    request.state.is_to_be_recognised = request.method not in READING
    return Visitor(request.state.cookie, request.client.host if request.client else "")


def service_of(request: Request) -> Service:
    """Return the service behind the pages. `create_app` has put it there."""
    return request.app.state.service


def job_of(request: Request, job_id: str) -> Job:
    """Return the job that the address names, or answer that there is none."""
    job = service_of(request).store.get(job_id)
    if job is None:
        raise HTTPException(404, "There is no such job. Old results are deleted after a while.")
    return job


# A page function that has an argument of one of these types is given it with every request.
Form = Annotated[dict[str, str], Depends(read_form)]
TheVisitor = Annotated[Visitor, Depends(visitor_of)]
TheService = Annotated[Service, Depends(service_of)]
TheJob = Annotated[Job, Depends(job_of)]


class BodyLimit:
    """Counts what a visitor sends, and stops when it is too much, whatever the request said of its length."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Hand the request on, with every piece of its body counted."""
        num_bytes = 0

        async def receive_and_count() -> Message:
            nonlocal num_bytes
            message = await receive()
            num_bytes += len(message.get("body", b""))
            if num_bytes > self.max_bytes:
                raise HTTPException(413, _too_long(self.max_bytes), headers={"Connection": "close"})
            return message

        await self.app(scope, receive_and_count, send)


def make_guard(
    max_bytes: int,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    """Return the function through which every request goes, on its way in and out."""

    async def guard(request: Request, answer: Callable[[Request], Awaitable[Response]]) -> Response:
        cookie = request.cookies.get(COOKIE, "")
        is_known = COOKIE_PATTERN.fullmatch(cookie) is not None
        request.state.cookie = cookie if is_known else secrets.token_urlsafe(16)
        request.state.is_to_be_recognised = False

        response = _problem_with(request, max_bytes) or await answer(request)
        if request.state.is_to_be_recognised and not is_known and response.status_code < 400:
            response.set_cookie(
                COOKIE,
                request.state.cookie,
                max_age=COOKIE_LIFETIME_S,
                httponly=True,
                samesite="lax",
                secure=request.url.scheme == "https",
            )
        response.headers.update(SECURITY_HEADERS)
        is_own = request.url.path.startswith(OWN_PAGES) or "job" in request.query_params
        response.headers.setdefault("Cache-Control", "private, no-store" if is_own else "no-cache")
        return response

    return guard


def _problem_with(request: Request, max_bytes: int) -> Response | None:
    """Refuse a request that is too long or does not say how long it is, or that a page of another website
    sent with this visitor's browser."""
    length = request.headers.get("content-length", "")
    if "transfer-encoding" in request.headers or (request.method == "POST" and not length.isdecimal()):
        return _refused(411, "The request does not say how long it is.")
    if length.isdecimal() and int(length) > max_bytes:
        return _refused(413, _too_long(max_bytes))
    if request.method not in READING and not _is_from_here(request):
        return _refused(403, "The request comes from another website.")
    return None


def _refused(status: int, problem: str) -> Response:
    """Return a refusal without reading the rest of the request: the connection ends."""
    return JSONResponse({"error": problem}, status, headers={"Connection": "close"})


def _too_long(max_bytes: int) -> str:
    return f"The request is longer than {max_bytes} bytes."


def _is_from_here(request: Request) -> bool:
    """Return whether a request comes from one of our own pages, or from no page at all, such as a script."""
    origin = request.headers.get("origin")
    try:
        return origin is None or urlsplit(origin).netloc == request.headers.get("host")
    except ValueError:  # no address
        return False
