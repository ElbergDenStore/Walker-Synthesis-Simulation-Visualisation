"""What it costs if the satellites fly a little lower than the circles for which a design is proven.

**How much lower.** The Earth is not a ball, and its field pulls an orbit off its circle:

- The flattening (J2) makes the radius swing twice per orbit, by J2 R^2 / (4 r) sin^2 i, at most 1.6 km.
- The difference between north and south (J3) gives the orbit an eccentricity of |J3| / (2 J2) (R / r) sin i,
  the *frozen eccentricity*, which station keeping can hold but not remove. So the radius swings once per
  orbit by |J3| / (2 J2) R sin i = 7.5 km sin i, whatever the orbit height.

(Vallado, Fundamentals of Astrodynamics and Applications, chapters 9 and 11.) SGP4 shows the same:
-7.4 to +7.0 km at 1000 km and 75 degrees (docs/findings.md, 9). Hence `LOWER_BY_m`.

**What that costs.** The place and the satellite keep their angle g at the Earth's centre, and the satellite
comes down to the radius r. It then stands at the elevation e with

    tan e = (cos g - R / r) / sin g,      so for a small loss of height    de = (R / r) cos e / d dr

with the slant range d. The loss is small high up, where d is large, and close to the zenith. Near 40 degrees
it is largest. This is exact on a ball if all satellites are equally much lower. In a real orbit, each is
at another height and also a little ahead or behind, so it is the size of the effect and not a bound.
"""

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.satellite_view import earth_central_angle_deg

LOWER_BY_m = 7e3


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
