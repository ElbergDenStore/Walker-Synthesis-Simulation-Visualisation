"""Orbits whose ground track repeats, and on how many different tracks a Walker Delta flies.

**The track.** A satellite that goes around R times while the Earth turns D times under its orbital plane is
then above the same place again and repeats its ground track. R and D have no common divisor. Both are counted
from the plane, which the flattened Earth turns slowly: one such turn of the Earth is 0.1 to 7 minutes shorter
or longer than a day against the stars. The repetition fixes the height for each inclination.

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
from dataclasses import dataclass

from scipy.optimize import brentq

from walkersim.geometry.orbit_drift import turns_per_day_under_plane

HIGHEST_ORBIT_m = 50_000e3


@dataclass(frozen=True)
class RepeatingTrack:
    """A ground track that closes after `turns` turns of the satellite and `days` turns of the Earth under the
    orbital plane."""

    turns: int
    days: int = 1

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

    def orbit_height_m(self, inclination_deg: float) -> float:
        """Return the height of the circular orbit with this inclination that repeats its track.

        The turning by the flattened Earth is that of `turns_per_day_under_plane`.
        """
        turns_per_day = self.turns / self.days
        return float(
            brentq(
                lambda height_m: float(turns_per_day_under_plane(height_m, inclination_deg)) - turns_per_day,
                0.0,
                HIGHEST_ORBIT_m,
                xtol=1e-4,
            )
        )

    def num_distinct_tracks(self, num_planes: int, sats_per_plane: int, phasing: int) -> int:
        """Return on how many different tracks the satellites of a Walker Delta fly."""
        num_sats = num_planes * sats_per_plane
        between_planes = self.turns * sats_per_plane + self.days * phasing
        return num_sats // math.gcd(num_sats, self.days * num_planes, between_planes)
