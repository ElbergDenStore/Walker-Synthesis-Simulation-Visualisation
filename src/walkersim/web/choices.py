"""What the first page offers to choose from, in plain words, and what each choice stands for.

The page is made from these lists (templates/start.html), and form.py turns the choices into a search. To add
one, such as another height, add it here.
"""

import math
from dataclasses import dataclass

from walkersim.plotting.plain_words import ARRANGEMENTS
from walkersim.web.limits import LARGEST_COUNTS


@dataclass(frozen=True)
class ViewChoice:
    """How high above the horizon a satellite must stand, as a person on the ground would say it."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    angle_deg: float

    @property
    def satellite_in_picture(self) -> tuple[float, float]:
        """Where a satellite at this angle is drawn: 100 from the person, with y pointing down."""
        angle_rad = math.radians(self.angle_deg)
        return 100 * math.cos(angle_rad), -100 * math.sin(angle_rad)


VIEW_CHOICES = (
    ViewChoice("open", "Open view", "At sea, on a plain or on a hilltop.", 10.0),
    ViewChoice("normal", "Normal view", "In the countryside, with some trees and houses around.", 20.0),
    ViewChoice("blocked", "Blocked view", "In a town, a forest or a valley.", 30.0),
)


@dataclass(frozen=True)
class HeightChoice:
    """A height at which the satellites can fly."""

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
    HeightChoice("compare", "Compare", "Eight heights from 500 to 1200 km. Takes longer.", (500, 1200, 8)),
)


@dataclass(frozen=True)
class ArrangementChoice:
    """A way to arrange the rings of satellites."""

    key: str
    """What the form sends."""
    name: str
    explanation: str
    kinds: tuple[str, ...]
    """The kinds of constellation that are searched, as a configuration calls them."""


ARRANGEMENT_CHOICES = (
    ArrangementChoice("both", "Try both", "You get the one that needs fewer satellites.", ("delta", "star")),
    ArrangementChoice(
        "delta",
        ARRANGEMENTS["delta"],
        "Spread evenly around the Earth. Engineers call this a Walker Delta.",
        ("delta",),
    ),
    ArrangementChoice(
        "star",
        ARRANGEMENTS["star"],
        "They cross at the poles like the segments of an orange: a Walker Star.",
        ("star",),
    ),
)

OWN = "own"
"""The key of the choice that has fields of its own to fill in."""
CHOICES = {
    "view": ("views of the sky", (*(choice.key for choice in VIEW_CHOICES), OWN)),
    "height": ("heights", (*(choice.key for choice in HEIGHT_CHOICES), OWN)),
    "arrangement": ("arrangements of the rings", tuple(choice.key for choice in ARRANGEMENT_CHOICES)),
}
"""The questions with a list to choose from: what a message calls the list, and the keys in it."""

NUMBERS = {
    "south_deg": ("The southern edge", -90, 90),
    "north_deg": ("The northern edge", -90, 90),
    "min_elevation_deg": ("The angle above the horizon", 0, 80),
    "lowest_km": ("The lowest height, in km,", 100, 50_000),
    "highest_km": ("The greatest height, in km,", 100, 50_000),
    "num_heights": ("The number of heights", 1, LARGEST_COUNTS["count"]),
    "most_rings": ("The largest number of rings", 2, LARGEST_COUNTS["num_planes"]),
    "most_per_ring": ("The largest number of satellites in a ring", 1, LARGEST_COUNTS["sats_per_plane"]),
    "first_tilt_deg": ("The smallest tilt", 0, 180),
    "last_tilt_deg": ("The largest tilt", 0, 180),
    "num_tilts": ("The number of tilts", 1, LARGEST_COUNTS["count"]),
}
"""What a message calls each number, and the smallest and largest that it can be. How much of it this server
takes is a question for limits.py."""
