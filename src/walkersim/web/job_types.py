"""What a job is: what a visitor asks for, and what became of it."""

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Literal

JobKind = Literal["search", "simulation", "explanation"]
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
    """One constellation of a search, for the question why it does not cover the region."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float | None
    """None for a Walker Star, which has none to choose."""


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
    place: str | None = None
    """The name of the place that was chosen from the list, for titles and for the view of the globe."""
    design: DesignChoice | None = None
    """For an explanation."""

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
