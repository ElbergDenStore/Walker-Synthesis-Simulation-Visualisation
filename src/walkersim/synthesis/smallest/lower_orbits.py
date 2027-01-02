"""What it costs if the satellites fly a little lower than the circles for which a design is proven.

**How much lower.** The Earth is not a ball, and its field pulls an orbit off its circle:

- The flattening (J2) makes the radius swing twice per orbit, by J2 R^2 / (4 r) sin^2 i, at most 1.6 km.
- The difference between north and south (J3) moves the eccentricity. Seen as an arrow towards the lowest
  point, it circles slowly around a fixed arrow, which points to the northernmost place of the orbit and has
  the length |J3| / (2 J2) (R / r) sin i, the *frozen eccentricity*.

An orbit that is put there and kept there, a *frozen orbit*, stays as it is: its radius swings once per orbit
by |J3| / (2 J2) R sin i = 7.5 km sin i, whatever the orbit height. Hence `LOWER_BY_m`. An orbit that starts
as a circle and is left alone does not stay so near: its arrow circles through zero and through twice the
frozen length, so after some weeks or months its radius swings by up to 15 km sin i.

(Vallado, Fundamentals of Astrodynamics and Applications, chapters 9 and 11.) SGP4, started with a mean
eccentricity of 0, swings by -7.4 to +7.0 km at 1000 km and 75 degrees (docs/findings.md, 9). That is no
second source: it uses the same term for J3.

**What that costs.** The place and the satellite keep their angle g at the Earth's centre, and the satellite
comes down to the radius r. It then stands at the elevation e with

    tan e = (cos g - R / r) / sin g,      so for a small loss of height    de = (R / r) cos e / d dr

with the slant range d. The loss is small high up, where d is large, and close to the zenith. Near 40 degrees
it is largest. This is exact on a ball if all satellites are equally much lower.

**What it leaves out.** It is the size of the effect and not a limit:

- A satellite on a frozen orbit is also ahead of its place on the circle, or behind it, by up to twice the
  eccentricity: 0.13, 0.12 and 0.10 degrees at 400, 1000 and 2000 km. That matters as much as the height,
  which takes 0.11, 0.08 and 0.05 degrees from the radius of a footprint at 20 degrees of elevation.
- The satellites are not all lower at once. On a frozen orbit they are lowest in the far north, so for a band
  there "all satellites 7 km lower" is fair, and near the equator it is too much. On orbits left alone it can
  be too little.
"""

import math
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Protocol

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.satellite_view import earth_central_angle_deg

LOWER_BY_m = 7e3
NOT_A_LIMIT = "This shows the size of the effect and is not a limit."
"""Said after every number from here, by the commands and on the pages."""


def rounded_loss(lost: float, num_decimals: int) -> float:
    """Return what a design would lose, an angle or a distance, as it is printed: rounded up, so that it is
    never said to lose less than it does."""
    return _rounded(lost, num_decimals, ROUND_CEILING)


def rounded_spare(spare: float, num_decimals: int) -> float:
    """Return what a design has to spare as it is printed: rounded down, so that it is never said to have more
    than it has. `margin_text` in `walkersim/synthesis/evaluation.py` does this for a margin in degrees."""
    return _rounded(spare, num_decimals, ROUND_FLOOR)


def _rounded(number: float, num_decimals: int, direction: str) -> float:
    return float(Decimal(str(number)).quantize(Decimal(1).scaleb(-num_decimals), direction))


def elevation_lost_deg(orbit_height_m: float, elevation_deg: float, lower_by_m: float = LOWER_BY_m) -> float:
    """Return how much lower a satellite stands in the sky if it is `lower_by_m` nearer to the Earth."""
    central_angle = np.radians(earth_central_angle_deg(orbit_height_m, elevation_deg))
    radius_ratio = EARTH_RADIUS_EQUATOR_m / (EARTH_RADIUS_EQUATOR_m + orbit_height_m - lower_by_m)
    lower_deg = np.degrees(np.arctan2(np.cos(central_angle) - radius_ratio, np.sin(central_angle)))
    return float(elevation_deg - lower_deg)


def margin_lost_deg(orbit_height_m: float, min_elevation_deg: float, lower_by_m: float = LOWER_BY_m) -> float:
    """Return by what angle at the Earth's centre a footprint shrinks if the satellite is that much lower."""
    lower_height_m = orbit_height_m - lower_by_m
    return float(
        earth_central_angle_deg(orbit_height_m, min_elevation_deg)
        - earth_central_angle_deg(lower_height_m, min_elevation_deg)
    )


class WithMargin(Protocol):
    """A design with its proven margin, of any search."""

    orbit_height_km: float
    margin_deg: float


def has_room(design: WithMargin, min_elevation_deg: float) -> bool:
    """Return whether the margin of a design is at least what it costs if all its satellites fly `LOWER_BY_m`
    lower. An estimate, as all of this, and made with the numbers before they are rounded for a text."""
    return design.margin_deg >= margin_lost_deg(design.orbit_height_km * 1e3, min_elevation_deg)


def elevation_with_room_deg(orbit_height_m: float, min_elevation_deg: float) -> float:
    """Return a minimum elevation to ask for instead, a little higher and in whole tenths of a degree. By this
    estimate, what covers at it still covers at `min_elevation_deg` if all its satellites fly `LOWER_BY_m`
    lower."""
    tenths = math.floor(min_elevation_deg * 10) + 1
    while tenths / 10 - elevation_lost_deg(orbit_height_m, tenths / 10) < min_elevation_deg:
        tenths += 1
    return tenths / 10
