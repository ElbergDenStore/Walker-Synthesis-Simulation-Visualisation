"""The commands of a job: what a person would type to get the same result.

They run in the folder of the job and name only files in it, so no path of the server is in any result:

    configuration.toml       what was asked
    result/                  the folder that the first command writes
    simulation/              after a search, a day with its best constellation
    pictures/                what everybody is shown, in plain words. Pictures elsewhere are for engineers
    engineers/               the day once more, with everything that their figures need, and these figures
"""

import shlex
from dataclasses import dataclass

from walkersim.config import SmallestSearchConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.web.configuration_text import configuration_of, satellites_needed
from walkersim.web.job_types import JobRequest
from walkersim.web.latitude_bands import side_of, view_point_of
from walkersim.web.settings import ServerSettings

CONFIGURATION = "configuration.toml"
RESULT = "result"
SEARCH_ASKED_ABOUT = "search"
"""The folder that stands for a search in a job that asks about it. It holds the configuration only."""
SMALLEST_DESIGN = f"{RESULT}/smallest_design.toml"
BEST_DESIGN = f"{RESULT}/best_design.toml"
DESIGN_OF_SEARCH = {"search": SMALLEST_DESIGN, "best_elevation": BEST_DESIGN}
"""For each kind of search, the file with the constellation that its page shows, as a simulation."""
SEARCHING = "Searching"
"""What the page of a job says during the search itself."""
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
    takes_minutes: bool = False
    """Whether the server says how long it may take (`--max-minutes`). It then ends by itself with what it has
    found until then."""

    def as_typed(self) -> str:
        """Return the command as a person types it."""
        return shlex.join(["walkersim", *self.arguments])

    def arguments_on(self, settings: ServerSettings) -> list[str]:
        """Return the arguments with those that depend on the server."""
        arguments = list(self.arguments)
        if self.takes_threads:
            arguments += ["--threads", str(settings.num_threads)]
        if self.takes_device and settings.device:
            arguments += ["--device", settings.device]
        if self.takes_minutes:
            arguments += ["--max-minutes", f"{settings.search_minutes:g}"]
        return arguments


def files_to_write(request: JobRequest) -> dict[str, str]:
    """Return the files that the commands read, by their names in the folder of the job."""
    is_about_search = request.kind in ("explanation", "nearest_miss")  # which they are given as its folder
    name = f"{SEARCH_ASKED_ABOUT}/config.toml" if is_about_search else CONFIGURATION
    return {name: request.configuration}


def commands_of(request: JobRequest) -> list[Command]:
    """Return the commands of a job in their order. The first do the work, the others draw."""
    return COMMANDS_OF_KIND[request.kind](request)


def commands_to_repeat(request: JobRequest) -> list[Command]:
    """Return the commands that make all that the page of a job can show: its own and, where there are any,
    those for the engineers' figures, which are another job. All run in one folder."""
    configuration = (DESIGN_OF_SEARCH | {"simulation": CONFIGURATION}).get(request.kind)
    figures = _engineers_figures(configuration, request) if configuration else []
    return [*commands_of(request), *figures]


def _search(request: JobRequest) -> list[Command]:
    """The numbers come first and are shown at once. Then follows what everybody looks at. What only engineers
    look at is a job of its own."""
    config, stand = configuration_of(request.configuration), _where_users_stand(request)
    if isinstance(config, SmallestSearchConfig):
        search = ("synthesize", "numerical", CONFIGURATION, "--output", RESULT, *stand)
        commands = [Command(search, SEARCHING, is_essential=True, takes_threads=True, takes_minutes=True)]
    else:
        search = ("synthesize", "grid", CONFIGURATION, "--output", RESULT, "--no-candidates", "--verbose")
        commands = [
            Command(search, SEARCHING, is_essential=True, takes_threads=True),
            Command(("synthesize", "designs", RESULT, *stand), "Writing down the designs", is_essential=True),
        ]
    commands.append(_globe(SMALLEST_DESIGN, request))
    if len(set(config.orbit_height_values_km())) > 1:
        figure = ("figure", "search", RESULT, "--plain", "--output", PICTURES)
        commands.append(Command(figure, f"Drawing satellites against {TERMS.orbit_height}", SMALLEST_DESIGN))
    return [*commands, _day(SMALLEST_DESIGN), _maps("simulation", request)]


def _best_elevation(request: JobRequest) -> list[Command]:
    """The same for the highest elevation that so many satellites guarantee. The pictures take it for the
    minimum elevation."""
    search = ("synthesize", "best-elevation", CONFIGURATION, "--output", RESULT, *_where_users_stand(request))
    return [
        Command(search, SEARCHING, is_essential=True, takes_threads=True, takes_minutes=True),
        _globe(BEST_DESIGN, request),
        _day(BEST_DESIGN),
        _maps("simulation", request),
    ]


def _where_users_stand(request: JobRequest) -> tuple[str, ...]:
    """Return the option that puts the users of the pictures on the side of the equator where the places
    are."""
    side = side_of(request.places)
    return () if side == "north" else ("--side", side)


def _day(design: str) -> Command:
    """Return the command that follows the best constellation of a search for a day."""
    simulate = ("simulate", design, "--output", "simulation", "--overwrite")
    doing = "Following the satellites for a day"
    return Command(simulate, doing, design, takes_threads=True, takes_device=True)


def _simulation(request: JobRequest) -> list[Command]:
    simulate = ("simulate", CONFIGURATION, "--output", RESULT, "--overwrite")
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
        _maps(RESULT, request),
    ]


def _nearest_miss(request: JobRequest) -> list[Command]:
    enough = request.design
    search = (
        "synthesize",
        "nearest-miss",
        SEARCH_ASKED_ABOUT,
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
        SEARCH_ASKED_ABOUT,
        f"--orbit-height-km={design.orbit_height_km!r}",
        f"--planes={design.num_planes}",
        f"--sats-per-plane={design.sats_per_plane}",
        f"--inclination-deg={design.inclination_deg!r}",
    ]
    if design.phasing is not None:
        explain.append(f"--phasing={design.phasing!r}")
    if design.plane_spacing_deg is not None:
        explain.append(f"--plane-spacing-deg={design.plane_spacing_deg!r}")
    return [
        Command(tuple(explain), "Looking for the worst place", is_essential=True),
        Command((*explain, "--draw", f"{RESULT}/Gap.png"), f"Drawing the {TERMS.coverage_gap}"),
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
    "best_elevation": _best_elevation,
    "simulation": _simulation,
    "nearest_miss": _nearest_miss,
    "explanation": _explanation,
    "figures": _figures,
}
