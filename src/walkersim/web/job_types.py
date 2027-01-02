"""What a job is: what a visitor asks for, and what became of it."""

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Literal

JobKind = Literal["search", "best_elevation", "simulation", "nearest_miss", "explanation", "figures"]
"""A search for the smallest constellation; one for the highest elevation that so many satellites guarantee;
a day with one constellation; the smaller constellation that comes closest to being enough;
why one that a visitor names is not enough; and the figures for engineers of what another job shows to
everybody. docs/conventions.md says how to add a kind."""
JobState = Literal["queued", "running", "done", "failed", "cancelled"]


@dataclass(frozen=True)
class Visitor:
    """Somebody who asks for something."""

    cookie: str
    """The random text that their browser keeps."""
    address: str = ""
    """The network address they come from."""


@dataclass(frozen=True)
class DesignChoice:
    """One constellation of a search."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float | None
    """None for a Walker Star, which has none to choose."""
    plane_spacing_deg: float | None = None
    """Between neighbouring planes of a Walker Star after a search without a grid. None for all others."""


@dataclass(frozen=True)
class JobRequest:
    """What a visitor asks for. It holds nothing that has not been checked (limits.py)."""

    kind: JobKind
    configuration: str
    """Of the search or the simulation, as TOML."""
    work: float = 1.0
    """How much there is to do, see `limits.CheckedConfiguration`."""
    family: str = ""
    """Jobs of one family take about as long if their work is about the same, for example "search delta"."""
    places: tuple[str, ...] = ()
    """The names of the places that were chosen from the list, for titles and for the pictures. The band that
    they need is in the configuration."""
    design: DesignChoice | None = None
    """For an explanation, the one to explain. For a nearest miss, the smallest one that is enough."""
    has_plane_limit_of_site: bool = False
    """Whether the largest number of orbital planes in the configuration is this website's and not the
    visitor's, because the search would take too long without one (plane_limit.py)."""
    min_satellites_in_view: int = 1
    """For a day with a design of a search, or the figures of it: how many satellites the search wanted in
    view at once. The configuration of a search says it itself (`configuration_text.satellites_needed`)."""
    asked_from: str | None = None
    """The id of the search on whose page this was asked for, to link back to it."""
    is_outdated: bool = False
    """Whether an older version of the program stored something here that this one does not know. Its files
    are still there, but its page cannot be shown."""

    def fingerprint(self, program: str) -> str:
        """Return the same text for the same request to the same version of the program."""
        content = json.dumps([program, asdict(self)], sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()


@dataclass(frozen=True)
class Job:
    """A request with what became of it. Times are seconds since 1970."""

    id: str
    """Random, so that only those who were given a job's address can open it."""
    request: JobRequest
    state: JobState
    created_at: float
    started_at: float | None
    finished_at: float | None
    num_attempts: int
    message: str
    """Why it failed, for the visitor."""

    @property
    def is_over(self) -> bool:
        """Whether nothing will change any more."""
        return self.state in ("done", "failed", "cancelled")
