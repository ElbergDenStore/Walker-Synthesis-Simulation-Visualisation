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

from walkersim.angle_text import full_angle
from walkersim.web import wording
from walkersim.web.job_types import Job
from walkersim.web.service import Service

HERE = Path(__file__).parent
COOKIE = "visitor"
COOKIE_LIFETIME_S = 365 * 86_400
COOKIE_PATTERN = re.compile(r"[A-Za-z0-9_-]{22}")
FORM_OVERHEAD = 4
"""A form writes some letters as three, and has other fields beside the configuration."""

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


def make_templates() -> Jinja2Templates:
    """Return the templates. Every value in them is escaped, and a misspelt name is an error."""
    environment = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.globals["words"] = wording
    environment.filters["angle"] = full_angle
    return Jinja2Templates(env=environment)


def page(request: Request, name: str, status: int = 200, **content: Any) -> Response:
    """Return a page made from a template."""
    return request.app.state.templates.TemplateResponse(request, name, content, status_code=status)


async def read_form(request: Request) -> dict[str, str]:
    """Return the fields of a form that a page sent. If a field comes twice, the last one counts."""
    body = (await request.body()).decode("utf-8", "replace")
    try:
        return dict(parse_qsl(body, keep_blank_values=True, max_num_fields=50))
    except ValueError:  # more fields than any page has
        return {}


def visitor_of(request: Request) -> str:
    """Return who asks: the random text in their cookie. `guard` has given one to everybody without."""
    return request.state.visitor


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
Visitor = Annotated[str, Depends(visitor_of)]
TheService = Annotated[Service, Depends(service_of)]
TheJob = Annotated[Job, Depends(job_of)]


def make_guard(
    max_text_bytes: int,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    """Return the function through which every request goes, on its way in and out."""

    async def guard(request: Request, answer: Callable[[Request], Awaitable[Response]]) -> Response:
        cookie = request.cookies.get(COOKIE, "")
        is_known = COOKIE_PATTERN.fullmatch(cookie) is not None
        request.state.visitor = cookie if is_known else secrets.token_urlsafe(16)

        is_change = request.method not in ("GET", "HEAD")
        problem = _problem_with(request, max_text_bytes * FORM_OVERHEAD) if is_change else None
        response = await answer(request) if problem is None else problem
        # Only those who ask for a job need to be recognised.
        if is_change and not is_known and problem is None:
            response.set_cookie(
                COOKIE,
                request.state.visitor,
                max_age=COOKIE_LIFETIME_S,
                httponly=True,
                samesite="lax",
                secure=request.url.scheme == "https",
            )
        response.headers.update(SECURITY_HEADERS)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response

    return guard


def _problem_with(request: Request, max_bytes: int) -> Response | None:
    """Refuse a request that is too long, or that a page of another website sent with this visitor's
    browser."""
    length = request.headers.get("content-length", "")
    if request.method == "POST" and not length.isdecimal():
        return JSONResponse({"error": "The request does not say how long it is."}, 411)
    if length.isdecimal() and int(length) > max_bytes:
        return JSONResponse({"error": f"The request is longer than {max_bytes} bytes."}, 413)
    origin = request.headers.get("origin")
    if origin is not None and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"error": "The request comes from another website."}, 403)
    return None
