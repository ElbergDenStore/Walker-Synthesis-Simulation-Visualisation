"""On which side of the equator the users of a simulated day stand.

A constellation serves a band south of the equator exactly as the same band north of it
(`walkersim/geometry/northern_image.py`). So one search answers for both, and the day with its design can show
either of them.
"""

from typing import Literal

from walkersim.config.simulation import ExcludedBox
from walkersim.geometry.northern_image import northern_image_deg

Side = Literal["south", "both"]
"""Where users stand if not in the band that was searched."""


def region_on_side(
    latitude_range_deg: tuple[float, float], side: Side | None
) -> tuple[tuple[float, float], tuple[ExcludedBox, ...]]:
    """Return the latitudes for the users of a simulation, and what lies between them without any.

    Without a `side` these are the latitudes that were searched.
    """
    if side is None:
        return latitude_range_deg, ()
    nearest_deg, farthest_deg = northern_image_deg(latitude_range_deg)
    if side == "south":
        return (-farthest_deg, 0.0 - nearest_deg), ()
    between = ExcludedBox(latitude_range_deg=(-nearest_deg, nearest_deg), longitude_range_deg=(-180.0, 180.0))
    return (-farthest_deg, farthest_deg), (between,) if nearest_deg > 0 else ()
