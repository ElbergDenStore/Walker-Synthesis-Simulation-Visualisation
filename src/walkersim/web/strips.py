"""The one strip that several places need, and the words for it.

A constellation serves a whole strip around the Earth, and the same strip on the other side of the equator
(geometry/northern_image.py). So places are put together by their distance from the equator: Denmark and New
Zealand need the strip from 34 to 58 degrees. The search always gets the northern one of the two. The pages
and the pictures show the side or sides on which the places are.
"""

import math
from collections.abc import Sequence
from typing import Literal

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.geometry.northern_image import northern_image_deg
from walkersim.web.places import Place, all_places
from walkersim.web.wording import strip_in_words

Side = Literal["north", "south", "both"]
Strip = tuple[float, float]
"""The southern and the northern edge, in degrees."""
MOST_NAMES = 3
"""A title with more places than this names so many and counts the rest."""


def strip_to_search(names: Sequence[str]) -> Strip | None:
    """Return the northern strip that these places need, or None if one of them is not in the list, or if
    there are none."""
    places = places_named(names)
    return northern_image_deg(*map(band_of, places)) if places else None


def side_of(names: Sequence[str]) -> Side:
    """Return on which side of the equator the places are. One that reaches across it is on both."""
    places = places_named(names)
    if all(place.south_deg >= 0 for place in places):
        return "north"
    return "south" if all(place.north_deg <= 0 for place in places) else "both"


def strip_to_show(names: Sequence[str]) -> Strip | None:
    """Return the strip as the first page shows it: the one that is searched, in the south if all places are
    there. static/places.js works out the same while a visitor chooses."""
    strip = strip_to_search(names)
    return strip and _on_side(strip, "south" if side_of(names) == "south" else "north")


def mirror_image(strip: Strip) -> Strip:
    """Return the strip that is as far on the other side of the equator."""
    return 0.0 - strip[1], 0.0 - strip[0]


def served_in_words(names: Sequence[str], searched_deg: Strip) -> str:
    """Return where the places have satellites, for example "from 59.8° north to 83.6° north", or "between
    34.4° and 57.8° from the equator, north and south"."""
    side = side_of(names)
    nearest_deg, farthest_deg = northern_image_deg(searched_deg)
    if side != "both":
        return strip_in_words(_on_side(searched_deg, side) if names else searched_deg)
    if nearest_deg == 0:
        return strip_in_words((-farthest_deg, farthest_deg))
    nearest, farthest = full_angle(nearest_deg), full_angle(farthest_deg)
    return f"between {nearest}° and {farthest}° from the equator, north and south"


def names_in_words(names: Sequence[str], most: int | None = None) -> str:
    """Return for example "Denmark, Iceland and Norway". Of more places than `most` and one, the last are
    counted."""
    if len(names) < 2:
        return "".join(names)
    short = [name.partition(",")[0] for name in names]  # "Lapland, in Finland"
    if most is not None and len(short) > most + 1:
        return f"{', '.join(short[:most])} and {len(short) - most} more"
    return f"{', '.join(short[:-1])} and {short[-1]}"


def view_point_of(names: Sequence[str]) -> tuple[float, float] | None:
    """Return the latitude and longitude above which the globe is drawn: the middle of the places, or the
    first of them if they lie on different sides of the Earth. None if no place was chosen."""
    points = [(place.view_latitude_deg, place.view_longitude_deg) for place in places_named(names)]
    if len(points) < 2:
        return points[0] if points else None
    latitude, longitude = np.radians(points).T
    x, y, z = np.mean(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    if math.hypot(x, y, z) < math.sqrt(0.5):
        return points[0]
    return round(math.degrees(math.atan2(z, math.hypot(x, y))), 1), round(math.degrees(math.atan2(y, x)), 1)


def places_named(names: Sequence[str]) -> list[Place]:
    """Return the places with these names, or none at all if one is not in the list any more."""
    listed = all_places()
    return [listed[name] for name in names] if all(name in listed for name in names) else []


def band_of(place: Place) -> Strip:
    """Return the latitudes between which a place lies, on its own side of the equator."""
    return place.south_deg, place.north_deg


def _on_side(strip: Strip, side: Side) -> Strip:
    """Return the strip north of the equator, or its image south of it."""
    northern = northern_image_deg(strip)
    return mirror_image(northern) if side == "south" else northern
