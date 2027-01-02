"""The pictures of "Orbital mechanics 101" that are files: four that move, and one that stands still.

They are in static/loops, made by `walkersim figure` (docs/plotting.md, "The moving pictures of the website").
Each loop has a still picture, for people whose browser asks for less motion and for pages without scripts.
"""

from dataclasses import dataclass

from walkersim.plotting.plain_words import TERMS as T


@dataclass(frozen=True)
class Picture:
    """One picture."""

    name: str
    """The figure that makes it, and the id of its place on a page."""
    file: str
    still: str
    """The file that is shown instead where nothing should move; the same one if it never does."""
    seen: str
    """What there is to see, for those who cannot see it."""
    caption: str


EARTH_TURNS = Picture(
    name="earth-turns",
    file="earth-turns.avif",
    still="earth-turns-still.jpg",
    seen=f"A globe turns under the {T.orbit} of one satellite. Track after track is drawn on the ground, "
    f"each further west, until a {T.band} all the way around the Earth is coloured.",
    caption=f"One satellite for one day, 7100 times as fast. The {T.orbit} stands still and the Earth turns "
    f"below it. Blue is where the satellite had an {T.elevation} of 15° or more at some time: in the end, a "
    f"whole {T.band}.",
)
GEOSTATIONARY = Picture(
    name="geostationary",
    file="geostationary.svg",
    still="geostationary.svg",
    seen="The Earth and a geostationary satellite. It stands 26° above the horizon in Denmark, 12° in Tromsø "
    "and 3° in Svalbard.",
    caption="A geostationary satellite never moves in the sky, but in the north it is low. Distances are to "
    "scale.",
)
PLANES_DRIFT = Picture(
    name="planes-drift",
    file="planes-drift.svg",
    still="planes-drift-still.svg",
    seen=f"Two pairs of {T.orbital_plane}s, seen from above the North Pole. Those of the same height and "
    f"{T.inclination} turn together and stay 60° apart. Those of 53° and 70° start together and are 89° "
    "apart after 46 days.",
    caption=f"Like the hands of a clock, each line leads to where its {T.plane} crosses the equator "
    "northward. Six days pass in a second.",
)
APOGEE_STAYS = Picture(
    name="apogee-stays",
    file="apogee-stays.svg",
    still="apogee-stays-still.svg",
    seen=f"Two long ellipses around the Earth. The apogee of the one with an {T.inclination} of 45° wanders "
    "from north to south and back within four years. That of the one with 63.4° stays in the north.",
    caption=f"Two {T.orbit}s, each seen face on. Four months pass in a second. The small dots show the "
    "satellite every hour: most are near the apogee, where it is slow.",
)
NORTH_LOWER = Picture(
    name="north-lower",
    file="north-lower.svg",
    still="north-lower-still.svg",
    seen=f"Two {T.orbit}s around the Earth, each a circle. The left one begins around the middle of the "
    "Earth. It moves south until, after 90 days, it is 14 km lower in the north and 14 km higher in the "
    f"south, and then comes back. The right one, a {T.frozen_orbit}, always stays 7 km lower in the north "
    "and 7 km higher in the south.",
    caption=f"Two {T.orbit}s at 1000 km with an {T.inclination} of 75°, each seen face on. Half a month "
    "passes in a second. The Earth and the height are to scale, but the shift is drawn 50 times too large: "
    "in reality you could not see it. The dotted circle is where both would be if the Earth were a perfect "
    "ball.",
)
