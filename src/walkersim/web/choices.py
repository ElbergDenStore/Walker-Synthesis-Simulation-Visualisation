"""What the first page offers to choose from, and what each choice stands for.

The page is made from these lists (templates/start.html), and form.py turns the choices into a search. To add
one, such as another height, add it here.
"""

import math
from dataclasses import dataclass

from walkersim import _core
from walkersim.config.smallest_search import LARGEST_NUM_SATS
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS
from walkersim.web.limits import LARGEST_COUNTS


@dataclass(frozen=True)
class QuestionChoice:
    """One of the two questions that this website answers. The other answers are the same for both, except
    that each takes as given what the other one looks for."""

    key: str
    """What the form sends."""
    name: str


SATELLITES, ELEVATION = "satellites", "elevation"
QUESTION_CHOICES = (
    QuestionChoice(SATELLITES, "How many satellites does it take?"),
    QuestionChoice(ELEVATION, "How good can N satellites be?"),
)


@dataclass(frozen=True)
class ViewChoice:
    """A minimum elevation, as a person on the ground would say it."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    angle_deg: float


VIEW_CHOICES = (
    ViewChoice("open", "Open view", "At sea, on a plain or on a hilltop.", 10.0),
    ViewChoice("normal", "Normal view", "In the countryside, with some trees and houses around.", 20.0),
    ViewChoice("blocked", "Blocked view", "In a town, a forest or a valley.", 30.0),
)


@dataclass(frozen=True)
class InViewChoice:
    """How many satellites every place needs in view at once, and what that is good for."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    number: int

    @property
    def satellites_in_picture(self) -> list[tuple[float, float]]:
        """Where so many satellites are drawn: 50 from the person, spread over the sky, with y pointing
        down."""
        angles_rad = [math.pi * (place + 1) / (self.number + 1) for place in range(self.number)]
        return [(50 * math.cos(angle), -50 * math.sin(angle)) for angle in angles_rad]


IN_VIEW_CHOICES = (
    InViewChoice("one", "At least one", "Enough for a connection.", 1),
    InViewChoice("two", "At least two", "A reserve, and a change to the next one without a break.", 2),
    InViewChoice("four", "At least four", "For finding a position, as satellite navigation does.", 4),
)


@dataclass(frozen=True)
class HeightChoice:
    """An orbit height, or several."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    heights_km: tuple[float, float, int]
    """Lowest, highest and how many."""


HEIGHT_CHOICES = (
    HeightChoice("low", "550 km", "Low, like most Starlink satellites.", (550, 550, 1)),
    HeightChoice("middle", "800 km", "Close to where the Iridium satellites fly.", (800, 800, 1)),
    HeightChoice("high", "1000 km", "A good first try.", (1000, 1000, 1)),
    HeightChoice("higher", "1200 km", "High, like the OneWeb satellites.", (1200, 1200, 1)),
    HeightChoice(
        "compare",
        "Compare",
        f"Eight {TERMS.orbit_height}s from 500 to 1200 km. Takes longer.",
        (500, 1200, 8),
    ),
)


@dataclass(frozen=True)
class ArrangementChoice:
    """The kinds of constellation to search."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    kinds: tuple[str, ...]
    """As a configuration calls them."""


@dataclass(frozen=True)
class PlanesChoice:
    """How many orbital planes a constellation may have."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    most_planes: int | None
    """None: as many as it takes."""


PLANES_CHOICES = (
    PlanesChoice(
        "any",
        "As many as it takes",
        f"You also see what fewer {TERMS.plane}s cost.",
        None,
    ),
    PlanesChoice("twelve", "At most 12", "As the satellites of OneWeb have.", 12),
    PlanesChoice("six", "At most 6", "As the satellites of GPS have.", 6),
    PlanesChoice("three", "At most 3", "As the satellites of Galileo have.", 3),
)


@dataclass(frozen=True)
class OrbitsChoice:
    """How the orbits are calculated."""

    key: str
    """What the form sends."""
    name: str
    explanation: str


CIRCLES, SGP4 = "circles", "sgp4"
ORBITS_CHOICES = (
    OrbitsChoice(
        CIRCLES, f"Perfect circles, {TERMS.proven}", "The answer holds for every place and every moment."
    ),
    OrbitsChoice(
        SGP4,
        f"Also with {TERMS.sgp4}, tested",
        "The usual model of real satellites, not a complete one: it adds the flattening of the Earth and its "
        "difference between north and south, but no air drag here, and no Sun or Moon below 5900 km. You "
        "get a second answer beside the first, tested at many places and moments. Takes about ten seconds "
        "longer, more for large answers.",
    ),
)

ARRANGEMENT_CHOICES = (
    ArrangementChoice("both", "Compare both", "You get the better one.", ("delta", "star")),
    ArrangementChoice(
        "delta", ARRANGEMENTS["delta"], f"Inclined {TERMS.plane}s, which cross each other.", ("delta",)
    ),
    ArrangementChoice(
        "star", ARRANGEMENTS["star"], f"Polar {TERMS.plane}s, which meet over the poles.", ("star",)
    ),
)

EXAMPLES = {
    "greenland": "the search that this page opens with.",
    "arctic": f"the smallest {TERMS.constellation}s of both kinds for the Arctic, at eight "
    f"{TERMS.orbit_height}s.",
    "regional_delta": f"a grid search, as in the paper behind this program: {TERMS.walker_delta}s for the "
    f"north, from 54.6° to 83.7°, at 71 {TERMS.orbit_height}s, with whole {TERMS.inclination}s only.",
    "star": f"the same for {TERMS.walker_star}s.",
    "global_delta": f"a grid search for {TERMS.walker_delta}s, for the {TERMS.latitude_band} from the "
    "equator to 30° north, at eight heights.",
    "iris2": f"a grid search from 30° to 60° north at two very different {TERMS.orbit_height}s, 1200 and "
    "8000 km: those of IRIS², Europe's plan for satellites of its own.",
    "default_walker_delta": f"no search: six hours with a {TERMS.walker_delta} of 56 satellites over the "
    "north, and how fast people there get data.",
    "default_walker_star": f"the same with a {TERMS.walker_star}.",
}
"""The texts to start from under "Advanced", by the names of the package's presets, and what each does."""

OWN = "own"
"""The key of the choice that has fields of its own to fill in."""
CHOICES = {
    "question": ("questions", tuple(choice.key for choice in QUESTION_CHOICES)),
    "view": (f"{TERMS.minimum_elevation}s", (*(choice.key for choice in VIEW_CHOICES), OWN)),
    "in_view": (
        f"numbers of satellites {TERMS.in_view}",
        (*(choice.key for choice in IN_VIEW_CHOICES), OWN),
    ),
    "height": (f"{TERMS.orbit_height}s", (*(choice.key for choice in HEIGHT_CHOICES), OWN)),
    "planes": (f"numbers of {TERMS.orbital_plane}s", (*(choice.key for choice in PLANES_CHOICES), OWN)),
    "orbits": (f"ways to calculate the {TERMS.orbit}s", tuple(choice.key for choice in ORBITS_CHOICES)),
    "arrangement": (f"kinds of {TERMS.constellation}", tuple(choice.key for choice in ARRANGEMENT_CHOICES)),
}
"""The questions with a list to choose from: what a message calls the list, and the keys in it."""

NUMBERS = {
    "south_deg": ("The southern edge", -90, 90),
    "north_deg": ("The northern edge", -90, 90),
    "min_elevation_deg": (f"The {TERMS.minimum_elevation}", 0, 80),
    "num_sats": ("The number of satellites", 1, LARGEST_NUM_SATS),
    "min_satellites_in_view": (f"The number of satellites {TERMS.in_view}", 1, _core.LARGEST_RANK),
    "lowest_km": (f"The lowest {TERMS.orbit_height}, in km,", 100, 50_000),
    "highest_km": (f"The greatest {TERMS.orbit_height}, in km,", 100, 50_000),
    "num_heights": (f"The number of {TERMS.orbit_height}s", 1, LARGEST_COUNTS["count"]),
    "most_planes": (f"The largest number of {TERMS.orbital_plane}s", 1, LARGEST_COUNTS["max_num_planes"]),
    "lowest_inclination_deg": (f"The smallest {TERMS.inclination}", 0, 180),
    "highest_inclination_deg": (f"The largest {TERMS.inclination}", 0, 180),
}
"""What a message calls each number, and the smallest and largest that it can be. How much of it this server
takes is a question for limits.py."""
