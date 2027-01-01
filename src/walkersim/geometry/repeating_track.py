"""Orbits whose ground track repeats, and on how many different tracks a Walker Delta flies.

**The track.** A satellite that goes around R times while the Earth turns D times under its orbital plane is
then above the same place again and repeats its ground track. R and D have no common divisor. Both are counted
from the plane, which the flattened Earth turns slowly: for low orbits, one such turn of the Earth is up to 30
minutes shorter (over the equator) or longer (the same the other way round) than one against the stars, and as
long as that over the poles. The repetition fixes the height for each inclination.

**Which height.** How fast a satellite goes around at a height is counted in two ways, and so there are two
heights for one track. `RepeatingTrack.orbit_height_m` takes the rule as an argument:

- `circle_mean_motion_deg_per_day`, the default: n = sqrt(mu / a^3). It is the height of the circle on which
  the package's propagators and the exact check put the satellite, so every design has this one.
- the mean motion of published orbits (`orbit_history/element_sets.py`), which contains a small change by the
  flattening: n (1 + 3/4 J2 (Re / a)^2 (3 cos^2(i) - 1)). It is the mean height that is compared with real
  satellites, and that an operator would hold. For 400 to 2000 km it is up to 7 km above the first one near
  the equator and 3 km below it over the poles; they are equal at 54.7 degrees.

**Distances.** The R northward crossings of the equator lie 360 / R degrees apart. Neighbours in space are not
neighbours in time if D is above 1.

**Distinct tracks.** A satellite with its node at the longitude g over the Earth, at the argument of latitude
u, flies on the track that crosses the equator at g + (D / R) u, or 360 / R degrees from there, and so on.
Two satellites follow each other on one track if these numbers agree. In a Walker Delta T/P/F with S
satellites per plane they differ by whole multiples of 360 / (R T) degrees: D P from one satellite to the next
in a plane, and R S + D F from one plane to the next. So the constellation flies on

    m = T / gcd(T, D P, R S + D F)

tracks, evenly spaced: 360 / (R m) degrees from one crossing to the next. The T / m satellites of a track
follow each other at equal distances, because the satellites of a Walker Delta form a group: whatever leads
from one of them to another leads from every one to another one.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

from scipy.optimize import brentq

from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_ROTATION_RATE_rad_s,
)
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY, apogee_drift_deg_per_day, node_drift_deg_per_day

HIGHEST_ORBIT_m = 50_000e3
"""Where the search for a height ends, above the geostationary orbit."""

MeanMotion = Callable[[float, float], float]
"""How fast a satellite goes around, in degrees per day, from the radius of its orbit in metres and its
inclination in degrees. What the flattened Earth turns within the plane is not in it."""


def circle_mean_motion_deg_per_day(orbit_radius_m: float, inclination_deg: float) -> float:
    """Return the mean motion on a circle by Kepler's third law, whatever the inclination."""
    del inclination_deg
    rate_rad_s = math.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / orbit_radius_m**3)
    return math.degrees(rate_rad_s) * SECONDS_PER_DAY


@dataclass(frozen=True)
class RepeatingTrack:
    """A ground track that closes after `turns` turns of the satellite and `days` turns of the Earth under the
    orbital plane."""

    turns: int
    days: int = 1
    """Turns of the Earth under the plane, each up to half an hour shorter or longer than a day."""

    def __post_init__(self) -> None:
        if self.turns < 1 or self.days < 1 or math.gcd(self.turns, self.days) != 1:
            raise ValueError(
                f"{self.turns} turns in {self.days} days: two whole numbers above 0 without a common divisor"
            )

    def __str__(self) -> str:
        return f"{self.turns}/{self.days}"

    @property
    def days_per_turn(self) -> float:
        """How far the Earth turns under the plane for each degree that a satellite moves along its orbit."""
        return self.days / self.turns

    @property
    def crossing_distance_deg(self) -> float:
        """From one northward crossing of the equator to the nearest other one of the same track."""
        return 360 / self.turns

    def orbit_height_m(
        self, inclination_deg: float, mean_motion: MeanMotion = circle_mean_motion_deg_per_day
    ) -> float:
        """Return the height of the circular orbit with this inclination that repeats its track, counted by
        the rule `mean_motion` (see "Which height" above).

        A turn is counted from one northward crossing of the equator to the next, as in
        `turns_per_day_under_plane`. A track that repeats only inside the Earth or above `HIGHEST_ORBIT_m` is
        a ValueError."""

        def turns_too_many(orbit_height_m: float) -> float:
            radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
            satellite = mean_motion(radius_m, inclination_deg) + float(
                apogee_drift_deg_per_day(radius_m, 0, inclination_deg)
            )
            earth = math.degrees(EARTH_ROTATION_RATE_rad_s) * SECONDS_PER_DAY
            earth_under_plane = earth - float(node_drift_deg_per_day(radius_m, 0, inclination_deg))
            return satellite / earth_under_plane - self.turns / self.days

        if turns_too_many(0.0) < 0 or turns_too_many(HIGHEST_ORBIT_m) > 0:
            raise ValueError(
                f"no orbit from the ground to {HIGHEST_ORBIT_m / 1e3:.0f} km repeats the track {self}"
            )
        return float(brentq(turns_too_many, 0.0, HIGHEST_ORBIT_m, xtol=1e-4))

    def num_distinct_tracks(self, num_planes: int, sats_per_plane: int, phasing: int) -> int:
        """Return on how many different tracks the satellites of a Walker Delta fly."""
        num_sats = num_planes * sats_per_plane
        between_planes = self.turns * sats_per_plane + self.days * phasing
        return num_sats // math.gcd(num_sats, self.days * num_planes, between_planes)
