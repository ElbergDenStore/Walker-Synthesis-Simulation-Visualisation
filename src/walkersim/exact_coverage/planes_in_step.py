"""Is a band of latitudes covered at all times by shells whose planes turn alike, while their satellites run
past each other?

    shells = (shell_of(walker_at_900_km), shell_of(walker_at_1200_km))
    margin_at_every_offset(shells, (54.6, 57.8), min_elevation_deg=25) >= 0      # covered, for ever

**When planes are in step.** The flattened Earth turns the planes of an orbit at a rate that depends on height
and inclination. Two heights have equal rates if their inclinations are matched (`matched_inclination_deg`).
Then the planes of both shells stand still against each other for ever. Their satellites do not: the lower
ones go around faster, and sooner or later every position of one shell along its orbits meets every position
of the other.

**What has to be asked.** A place is given by its latitude and its longitude among the planes, which both
shells share. If the first shell leaves it without a satellite at some phase of its own, and the second one
at some phase of its own, both happen at once some day. So every such place must be served by one of the
shells alone, at all its phases. (Of two shells whose planes turn against each other as well, one alone must
serve a whole latitude.)

**The proof.** The margin of a place from one shell, the lowest over all phases of this shell, changes with
the place no faster than the margin itself does (`margin.py`). So places are taken in boxes. At the middle of
a box the phases are looked at in even steps, and what the margin can lose between two looks is taken off.
Then what it can lose up to the corners of the box is taken off as well. The box is served if that leaves at
least 0 for one of the shells. Boxes that are not decided are cut in four, with finer steps of the phase.

It holds for circles that the flattened Earth turns steadily (J2 alone), like every proof here.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.margin import margin_geometry, require_finite
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.geometry.orbit_drift import node_drift_deg_per_day

FIRST_BOX_deg = 2.0
MOST_HALVINGS = 9
"""After so many a box is 0.004 degrees wide, and what is still open then is left open."""
POINTS_AT_ONCE = 200_000


@dataclass(frozen=True)
class ShellOfPlanes:
    """One shell, whose satellites stand alike again after a part of a turn."""

    orbits: tuple[CircularOrbit, ...]
    """Of one height and one inclination."""
    sats_per_plane: int
    """At equal distances in each plane."""


def plane_drift_deg_per_day(orbit_height_m: float, inclination_deg: float) -> float:
    """Return how fast the flattened Earth turns the plane of a circular orbit, eastward."""
    return float(node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + orbit_height_m, 0, inclination_deg))


def matched_inclination_deg(
    orbit_height_m: float, inclination_deg: float, other_height_m: float
) -> float | None:
    """Return the inclination at which planes at another height turn as fast as those given. None if there is
    none."""

    def turns_ahead(other_inclination_deg: float) -> float:
        return plane_drift_deg_per_day(other_height_m, other_inclination_deg) - rate

    rate = plane_drift_deg_per_day(orbit_height_m, inclination_deg)
    if turns_ahead(0.0) > 0 or turns_ahead(180.0) < 0:
        return None
    return float(brentq(turns_ahead, 0.0, 180.0, xtol=1e-10))


@dataclass(frozen=True)
class MarginAtEveryOffset:
    """What is known of the lowest margin over all places and all offsets of the satellites, in degrees."""

    proven_deg: float
    """It is not below this. At least 0: covered."""
    met_deg: float
    """It is not above this. Below 0: there is a gap."""


def margin_at_every_offset(
    shells: Sequence[ShellOfPlanes], latitude_range_deg: tuple[float, float], min_elevation_deg: float
) -> MarginAtEveryOffset:
    """Return whether the shells serve every longitude of a band together, whatever the offset between their
    satellites. Their nodes must be counted from one meridian, and their planes must turn alike.

    The search ends at the first gap, and where every box is served. Then `proven_deg` is the lowest limit of
    any box, which is a little below the margin itself."""
    views = [_View(shell, latitude_range_deg, min_elevation_deg) for shell in shells]
    _check_in_step(shells)
    south, north = np.radians(latitude_range_deg)
    size = math.radians(FIRST_BOX_deg)
    rows, columns = max(1, math.ceil((north - south) / size)), math.ceil(2 * np.pi / size)
    half_latitude, half_longitude = (north - south) / rows / 2, np.pi / columns
    latitudes, longitudes = (
        grid.ravel()
        for grid in np.meshgrid(
            south + half_latitude * (2 * np.arange(rows) + 1), half_longitude * (2 * np.arange(columns) + 1)
        )
    )
    proven, met = np.inf, np.inf
    for _ in range(MOST_HALVINGS):
        limits, margins = np.full(len(latitudes), -np.inf), np.full(len(latitudes), -np.inf)
        nearest_equator = np.maximum(np.abs(latitudes) - half_latitude, 0)
        for view in views:
            at_middle, lost_between_looks = view.lowest_over_phases(
                latitudes, longitudes, step=max(half_latitude, half_longitude) / 2
            )
            lost = view.geometry.rate_per_ground_angle * np.hypot(
                half_latitude, half_longitude * np.cos(nearest_equator)
            )
            limits = np.maximum(limits, at_middle - lost_between_looks - lost)
            margins = np.maximum(margins, at_middle)
        met = min(met, float(margins.min()))
        if met < 0:
            return MarginAtEveryOffset(math.degrees(min(proven, float(limits.min()))), math.degrees(met))
        is_open = limits < 0
        proven = min(proven, float(limits[~is_open].min(initial=np.inf)))
        if not is_open.any():
            return MarginAtEveryOffset(math.degrees(proven), math.degrees(met))
        half_latitude, half_longitude = half_latitude / 2, half_longitude / 2
        latitudes = (latitudes[is_open, None] + half_latitude * np.array([-1, -1, 1, 1])).ravel()
        longitudes = (longitudes[is_open, None] + half_longitude * np.array([-1, 1, -1, 1])).ravel()
    return MarginAtEveryOffset(-math.inf, math.degrees(met))


class _View:
    """One shell, seen from places among its planes."""

    def __init__(
        self, shell: ShellOfPlanes, latitude_range_deg: tuple[float, float], min_elevation_deg: float
    ) -> None:
        self._pattern = Pattern(shell.orbits, inertial_to_earth=np.eye(3))
        self._repeats_after = 2 * np.pi / shell.sats_per_plane
        self.geometry = margin_geometry(self._pattern.orbit_radius_m, min_elevation_deg, latitude_range_deg)

    def lowest_over_phases(
        self, latitudes: np.ndarray, longitudes: np.ndarray, step: float
    ) -> tuple[np.ndarray, float]:
        """Return the lowest margin of each place among even steps of the phase, and how much lower it can be
        between two of them. In radians."""
        count = math.ceil(self._repeats_after / step)
        phases = (np.arange(count) + 0.5) * self._repeats_after / count
        lowest = []
        for some in np.array_split(
            np.arange(len(latitudes)), math.ceil(len(latitudes) * count / POINTS_AT_ONCE)
        ):
            points = np.stack(
                [
                    np.repeat(latitudes[some], count),
                    np.repeat(longitudes[some], count),
                    np.tile(phases, len(some)),
                ],
                axis=1,
            )
            margins = self.geometry.margin(self._pattern.highest_satellite(points))
            require_finite("the margin of a point", margins)
            lowest.append(margins.reshape(len(some), count).min(axis=1))
        return np.concatenate(lowest), self.geometry.rate_per_orbit_angle * self._repeats_after / count / 2


def _check_in_step(shells: Sequence[ShellOfPlanes]) -> None:
    """Raise ValueError unless all planes turn alike, to what rounding allows: 0.004 degrees in a year."""
    rates = [
        plane_drift_deg_per_day(
            shell.orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m, math.degrees(shell.orbits[0].inclination_rad)
        )
        for shell in shells
    ]
    if max(rates) - min(rates) > 1e-5:
        raise ValueError(
            f"the planes of the shells turn apart by {max(rates) - min(rates):.5f} degrees a day"
        )
