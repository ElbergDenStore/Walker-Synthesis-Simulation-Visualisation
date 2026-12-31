"""The commands of a job: what a person would type to get the same result.

They run in the folder of the job and name only files in it, so no path of the server is in any result:

    configuration.toml       what was asked
    second.toml              the same for the other kind of constellation, if both are searched
    result/                  the folder that the first command writes
    second/                  that of the second search
    smallest_design.toml     the smallest design of the two searches
    simulation/              a day with it
    pictures/                what everybody is shown, in plain words. Pictures elsewhere are for engineers
    engineers/               the day once more, with everything that their figures need, and these figures
"""

import shlex
from dataclasses import dataclass

from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_types import JobRequest
from walkersim.web.latitude_bands import side_of, view_point_of

CONFIGURATION, SECOND_CONFIGURATION = "configuration.toml", "second.toml"
SEARCHES = ("result", "second")
"""The folders of the first and the second search."""
SEARCHES_ASKED_ABOUT = ("search", "second-search")
"""The same for a job that asks about searches. They hold the configurations only."""
SMALLEST_DESIGN = "smallest_design.toml"
PICTURES = "pictures"
ENGINEERS = "engineers"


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
        """Return the arguments with those that depend on the server. `device` is empty for the
        processor."""
        arguments = list(self.arguments)
        if self.takes_threads:
            arguments += ["--threads", str(num_threads)]
        if self.takes_device and device:
            arguments += ["--device", device]
        return arguments


def files_to_write(request: JobRequest) -> dict[str, str]:
    """Return the files that the commands read, by their names in the folder of the job."""
    names = (CONFIGURATION, SECOND_CONFIGURATION)
    if request.kind in ("explanation", "nearest_miss"):  # they ask about searches, given as their folders
        names = tuple(f"{folder}/config.toml" for folder in SEARCHES_ASKED_ABOUT)
    return dict(zip(names, request.configurations, strict=False))


def commands_of(request: JobRequest) -> list[Command]:
    """Return the commands of a job in their order. The first do the work, the others draw."""
    return COMMANDS_OF_KIND[request.kind](request)


def commands_to_repeat(request: JobRequest) -> list[Command]:
    """Return the commands that make all that the page of a job can show: its own and, where there are any,
    those for the engineers' figures, which are another job. All run in one folder."""
    configuration = {"search": SMALLEST_DESIGN, "simulation": CONFIGURATION}.get(request.kind)
    figures = _engineers_figures(configuration, request) if configuration else []
    return [*commands_of(request), *figures]


def _search(request: JobRequest) -> list[Command]:
    """The numbers come first and are shown at once. Then follows what everybody looks at. What only engineers
    look at is a job of its own."""
    searches = list(
        zip((CONFIGURATION, SECOND_CONFIGURATION), SEARCHES, request.configurations, strict=False)
    )
    folders = [folder for _, folder, _ in searches]
    side = side_of(request.places)
    stand = () if side == "north" else ("--side", side)
    commands = [
        Command(
            ("synthesize", "numerical", file, "--output", folder, "--no-candidates", "--verbose"),
            f"Trying {ARRANGEMENTS[configuration_of(text).kind]}s",
            is_essential=True,
            takes_threads=True,
        )
        for file, folder, text in searches
    ]
    commands += [
        Command(
            ("synthesize", "designs", *folders, "--smallest", SMALLEST_DESIGN, *stand),
            "Comparing the results",
            is_essential=True,
        ),
        _globe(SMALLEST_DESIGN, request),
    ]
    if len(set(configuration_of(request.configuration).orbit_height_values_km())) > 1:
        figure = ("figure", "search", folders[0], "--plain", "--output", PICTURES)
        compare = ("--compare", folders[1]) if len(folders) > 1 else ()
        commands.append(
            Command((*figure, *compare), f"Drawing satellites against {TERMS.orbit_height}", SMALLEST_DESIGN)
        )
    simulate = ("simulate", SMALLEST_DESIGN, "--output", "simulation", "--overwrite")
    return [
        *commands,
        Command(
            simulate,
            "Following the satellites for a day",
            SMALLEST_DESIGN,
            takes_threads=True,
            takes_device=True,
        ),
        _maps("simulation", request),
    ]


def _simulation(request: JobRequest) -> list[Command]:
    simulate = ("simulate", CONFIGURATION, "--output", "result", "--overwrite")
    has_link = configuration_of(request.configuration).link is not None  # which a GPU cannot simulate
    return [
        Command(
            simulate,
            "Following the satellites",
            is_essential=True,
            takes_threads=True,
            takes_device=not has_link,
        ),
        _globe(CONFIGURATION, request),
        _maps("result", request),
    ]


def _nearest_miss(request: JobRequest) -> list[Command]:
    enough = request.design
    search = (
        "synthesize",
        "nearest-miss",
        *SEARCHES_ASKED_ABOUT[: len(request.configurations)],
        f"--orbit-height-km={enough.orbit_height_km!r}",
        f"--fewer-than={enough.num_planes * enough.sats_per_plane}",
        "--plain",
        "--output",
        PICTURES,
    )
    return [
        Command(
            search, f"Looking for the smaller {TERMS.constellation} that comes closest", is_essential=True
        )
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
        Command((*explain, "--draw", "result/Gap.png"), f"Drawing the {TERMS.coverage_gap}"),
    ]


def _globe(configuration: str, request: JobRequest) -> Command:
    """Return the command that draws the satellites, seen from above the chosen places if there are any."""
    view = ["view", configuration, "--users", "covered", "--region", "--plain"]
    view += [*_enough_satellites(request), "--output", f"{PICTURES}/Globe.png"]
    view_point = view_point_of(request.places)
    if view_point is not None:
        latitude_deg, longitude_deg = view_point
        view += ["--camera", f"{latitude_deg:g}", f"{longitude_deg:g}"]
    return Command(tuple(view), "Drawing the Earth with the satellites", configuration)


def _enough_satellites(request: JobRequest) -> list[str]:
    """Return the option that tells a picture how many satellites a place needs, if more than one."""
    needed = satellites_needed(request)
    return ["--min-satellites-in-view", str(needed)] if needed > 1 else []


def _maps(simulation: str, request: JobRequest) -> Command:
    """Return the command that draws the maps of a simulation for everybody."""
    figure = ("figure", "run", simulation, "--plain", *_enough_satellites(request), "--output", PICTURES)
    return Command(figure, "Drawing the map", f"{simulation}/result.h5")


def _figures(request: JobRequest) -> list[Command]:
    return _engineers_figures(CONFIGURATION, request)


def _engineers_figures(configuration: str, request: JobRequest) -> list[Command]:
    """Return the commands that simulate again and draw every figure. This simulation also keeps which
    satellite serves each user, which the maps for everybody do not need and a GPU cannot say."""
    simulate = ("simulate", configuration, "--output", ENGINEERS, "--store-service", "--overwrite")
    return [
        Command(simulate, "Following the satellites", configuration, is_essential=True, takes_threads=True),
        Command(
            ("figure", "run", ENGINEERS, *_enough_satellites(request)),
            "Drawing the figures",
            is_essential=True,
        ),
    ]


COMMANDS_OF_KIND = {
    "search": _search,
    "simulation": _simulation,
    "nearest_miss": _nearest_miss,
    "explanation": _explanation,
    "figures": _figures,
}
