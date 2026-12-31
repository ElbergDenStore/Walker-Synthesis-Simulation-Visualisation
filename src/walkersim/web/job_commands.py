"""The commands of a job: what a person would type to get the same result.

They run in the folder of the job and name only files in it, so no path of the server is in any result:

    configuration.toml    what was asked
    result/               the folder that the first command writes
    simulation/           of a search: a day with the smallest design
"""

import shlex
from dataclasses import dataclass

from walkersim.web.job_types import Job, JobRequest
from walkersim.web.places import view_point_of
from walkersim.web.wording import configuration_of

CONFIGURATION = "configuration.toml"
SEARCH_CONFIGURATION = "search/config.toml"
"""Where `synthesize explain` looks for it, given the folder `search`."""
SMALLEST_DESIGN = "result/smallest_design.toml"
KEEP_SERVICE = "--store-service"
"""Keeps which satellite serves each user. A GPU cannot say that, it only counts."""


@dataclass(frozen=True)
class Command:
    """One `walkersim` command."""

    arguments: tuple[str, ...]
    doing: str
    """What the job's page says meanwhile: "Drawing the globe"."""
    needs: str | None = None
    """A file without which there is nothing to do, for example because no design was found."""
    is_essential: bool = False
    """Whether the job has failed if this fails. A picture that cannot be drawn is only missing."""
    takes_threads: bool = False
    """Whether the server says how many processors it may use (`--threads`)."""
    takes_device: bool = False
    """Whether the server may have it done by a GPU."""

    def as_typed(self) -> str:
        """Return the command as a person types it."""
        return shlex.join(["walkersim", *self.arguments])

    def arguments_on(self, num_threads: int, device: str) -> list[str]:
        """Return the arguments with those that depend on the server. `device` is empty for
        the processor."""
        arguments = list(self.arguments)
        if self.takes_threads:
            arguments += ["--threads", str(num_threads)]
        if self.takes_device and device:
            arguments.remove(KEEP_SERVICE)
            arguments += ["--device", device]
        return arguments


def configuration_file(job: Job) -> str:
    """Return the name of the file that holds the configuration of the job."""
    return SEARCH_CONFIGURATION if job.request.kind == "explanation" else CONFIGURATION


def commands_of(request: JobRequest) -> list[Command]:
    """Return the commands of a job in their order. The first does the work, the others draw."""
    return {"search": _search, "simulation": _simulation, "explanation": _explanation}[request.kind](request)


def _search(request: JobRequest) -> list[Command]:
    search = ("synthesize", "numerical", CONFIGURATION, "--output", "result", "--no-candidates")
    return [
        Command(search, "Searching", is_essential=True, takes_threads=True),
        Command(("synthesize", "designs", "result"), "Checking the designs", is_essential=True),
        Command(("figure", "search", "result"), "Drawing satellites against height", SMALLEST_DESIGN),
        _globe(SMALLEST_DESIGN, "result/figures/Globe.png", request),
        Command(
            ("simulate", SMALLEST_DESIGN, "--output", "simulation", KEEP_SERVICE, "--overwrite"),
            "Following the constellation for a day",
            SMALLEST_DESIGN,
            takes_threads=True,
            takes_device=True,
        ),
        Command(("figure", "run", "simulation"), "Drawing the maps", "simulation/result.h5"),
    ]


def _simulation(request: JobRequest) -> list[Command]:
    simulate = ("simulate", CONFIGURATION, "--output", "result", KEEP_SERVICE, "--overwrite")
    has_link = configuration_of(request.configuration).link is not None  # which a GPU cannot simulate
    return [
        Command(simulate, "Simulating", is_essential=True, takes_threads=True, takes_device=not has_link),
        _globe(CONFIGURATION, "result/figures/Globe.png", request),
        Command(("figure", "run", "result"), "Drawing the maps", "result/result.h5"),
    ]


def _explanation(request: JobRequest) -> list[Command]:
    design = request.design
    explain = [
        "synthesize",
        "explain",
        "search",
        f"--orbit-height-km={design.orbit_height_km!r}",
        f"--planes={design.num_planes}",
        f"--sats-per-plane={design.sats_per_plane}",
        f"--inclination-deg={design.inclination_deg!r}",
    ]
    if design.phasing is not None:
        explain.append(f"--phasing={design.phasing!r}")
    return [
        Command(tuple(explain), "Looking for the worst place", is_essential=True),
        Command((*explain, "--draw", "result/Gap.png"), "Drawing the gap"),
    ]


def _globe(configuration: str, picture: str, request: JobRequest) -> Command:
    """Return the command that draws the constellation, seen from above the chosen place if there is one."""
    view = ["view", configuration, "--users", "covered", "--region", "--output", picture]
    view_point = view_point_of(request.place)
    if view_point is not None:
        latitude_deg, longitude_deg = view_point
        view += ["--camera", f"{latitude_deg:g}", f"{longitude_deg:g}"]
    return Command(tuple(view), "Drawing the globe", configuration)
