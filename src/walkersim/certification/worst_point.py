"""The worst covered point of a latitude zone, at one time or over all time, with a proof.

**Why all time is one angle.** Circular two-body orbits of one radius turn at one rate, so the whole pattern
of satellites is given by a single angle, the phase: how far every satellite has moved along its circle.
After one satellite spacing, 360 degrees / S with S satellites per plane, the pattern repeats. A zone
bounded by two latitudes looks the same however far the Earth has turned about its axis. So a zone is
covered at all times exactly if it is covered at every phase from 0 to 360 / S degrees; the start time does
not matter. (The axis itself moves by 0.006 degrees a year against the orbits; `exact_check` accounts for
that.)

**How the worst point is found.** Branch and bound on boxes of latitude, longitude and phase. The margin at
the middle of a box, less the largest possible change to its corners (`margin.py`), is a lower bound for the
whole box. Boxes that cannot hold the worst point are dropped, the others are halved. What remains is the
lowest margin to within a tolerance, for every point and every phase, not only for the ones evaluated. The
only thing the proof leaves out is the rounding of double precision, about 1e-14 against margins of 1e-5 and
more.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.certification.margin import MarginGeometry, ellipsoid_point

FIRST_BOX_WIDTH = np.radians([3.0, 6.0, 3.0])
"""Latitude, longitude and phase; affects only the speed."""
POINTS_PER_BATCH = 4096
POINTS_IN_FIRST_BATCH = 512
"""Enough to meet the gaps of a design that is clearly too small."""


class Pattern:
    """All satellites of one shell, as a function of the phase."""

    def __init__(self, orbits: Sequence[CircularOrbit], inertial_to_earth: np.ndarray) -> None:
        """`inertial_to_earth` is the rotation `[3, 3]` to axes of which the third is the Earth's axis."""
        node = np.array([orbit.ascending_node_rad for orbit in orbits])
        inclination = np.array([orbit.inclination_rad for orbit in orbits])
        along_orbit = np.array([orbit.argument_of_latitude_rad for orbit in orbits])
        to_node = np.array([np.cos(node), np.sin(node), np.zeros_like(node)])
        to_highest = np.array(
            [-np.cos(inclination) * np.sin(node), np.cos(inclination) * np.cos(node), np.sin(inclination)]
        )
        now = np.cos(along_orbit) * to_node + np.sin(along_orbit) * to_highest
        quarter_orbit_later = -np.sin(along_orbit) * to_node + np.cos(along_orbit) * to_highest

        self.orbit_radius_m = orbits[0].radius_m
        # Unit vectors [xyz, satellite]. At phase t the direction is now cos t + quarter_orbit_later sin t.
        self._now = inertial_to_earth @ now
        self._quarter_orbit_later = inertial_to_earth @ quarter_orbit_later

    def highest_satellite(self, points: np.ndarray) -> np.ndarray:
        """Return the sine of the elevation of the highest satellite, `[point]`.

        `points` are `[point, (latitude, longitude, phase)]` in radians.
        """
        latitude, longitude, phase = points.T
        axis_distance_m, height_m, _ = ellipsoid_point(latitude)
        cos_longitude, sin_longitude = np.cos(longitude), np.sin(longitude)
        cos_latitude, sin_latitude = np.cos(latitude), np.sin(latitude)
        up = np.stack([cos_latitude * cos_longitude, cos_latitude * sin_longitude, sin_latitude], axis=1)
        user_m = np.stack(
            [axis_distance_m * cos_longitude, axis_distance_m * sin_longitude, height_m], axis=1
        )

        orbit_m = self.orbit_radius_m
        up_to_satellite_m = orbit_m * self._dot(up, phase)
        user_to_satellite_m2 = orbit_m * self._dot(user_m, phase)
        user_up_m = np.sum(up * user_m, axis=1)[:, None]
        user_squared_m2 = np.sum(user_m**2, axis=1)[:, None]
        slant_range_m = np.sqrt(orbit_m**2 + user_squared_m2 - 2 * user_to_satellite_m2)
        return ((up_to_satellite_m - user_up_m) / slant_range_m).max(axis=1)

    def _dot(self, vectors: np.ndarray, phase: np.ndarray) -> np.ndarray:
        """Return each vector times each satellite's direction at that phase, `[point, satellite]`."""
        # The phase turns the satellites; it can be put on the vectors instead, which are far fewer numbers.
        now = (np.cos(phase)[:, None] * vectors) @ self._now
        return now + (np.sin(phase)[:, None] * vectors) @ self._quarter_orbit_later


@dataclass(frozen=True)
class WorstPoint:
    """The lowest margin found and where, all angles in radians."""

    margin: float
    """At the point below, so an upper bound of the lowest margin."""
    lower_bound: float
    """No point at any phase has a margin below this."""
    latitude: float
    longitude: float
    """In the axes of `Pattern`, which do not turn with the Earth."""
    phase: float
    num_points: int
    """How many points were evaluated."""


def find_worst_point(
    pattern: Pattern,
    geometry: MarginGeometry,
    latitude_range: tuple[float, float],
    longitude_range: tuple[float, float],
    phase_range: tuple[float, float],
    tolerance: float = np.radians(1e-3),
    stop_at_gap: bool = False,
) -> WorstPoint:
    """Return the point of lowest margin within the ranges (radians).

    The margin is at most `tolerance` above the true lowest one. With `stop_at_gap` the question is only
    whether there is an uncovered point: the search returns the first one it meets, or ends as soon as the
    lower bound is 0. A single phase is a range of width 0.
    """
    ranges = np.array([latitude_range, longitude_range, phase_range])
    middles, half_widths = first_boxes(ranges)
    lowest, where, num_points = np.inf, middles[0], 0
    lower_bound = np.inf
    while len(middles):
        kept_middles, kept_widths = [], []
        for batch in batches(len(middles)):
            margin = geometry.margin(pattern.highest_satellite(middles[batch]))
            num_points += len(margin)
            if margin.min() < lowest:
                lowest, where = float(margin.min()), middles[batch][margin.argmin()]
            if (stop_at_gap and lowest < 0) or lowest <= geometry.lowest_margin:
                return WorstPoint(lowest, geometry.lowest_margin, *where.tolist(), num_points)

            change = largest_change(middles[batch], half_widths[batch], geometry)
            box_bound = margin - np.hypot(change[:, 0], change[:, 1]) - change[:, 2]
            drop_above = 0.0 if stop_at_gap else lowest - tolerance
            is_kept = box_bound < drop_above
            lower_bound = min(lower_bound, box_bound[~is_kept].min(initial=np.inf))
            halves = halve(middles[batch][is_kept], half_widths[batch][is_kept], change[is_kept])
            kept_middles.append(halves[0])
            kept_widths.append(halves[1])
        middles, half_widths = np.concatenate(kept_middles), np.concatenate(kept_widths)
    return WorstPoint(lowest, lower_bound, *where.tolist(), num_points)


def batches(count: int) -> list[slice]:
    """Return slices that cover `count` boxes, a small one first."""
    edges = [0, *range(POINTS_IN_FIRST_BATCH, count, POINTS_PER_BATCH), count]
    return [slice(first, end) for first, end in pairwise(edges)]


def first_boxes(ranges: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return middles and half widths `[box, (latitude, longitude, phase)]` that fill the ranges."""
    widths = ranges[:, 1] - ranges[:, 0]
    counts = np.maximum(np.ceil(widths / FIRST_BOX_WIDTH), 1).astype(int)
    half_width = widths / counts / 2
    axes = [
        first + (2 * np.arange(count) + 1) * half
        for first, count, half in zip(ranges[:, 0], counts, half_width, strict=True)
    ]
    middles = np.stack([axis.ravel() for axis in np.meshgrid(*axes, indexing="ij")], axis=1)
    # In mixed order, the first batch already samples the whole zone.
    middles = np.random.default_rng(0).permutation(middles)
    return middles, np.tile(half_width, (len(middles), 1))


def largest_change(middles: np.ndarray, half_widths: np.ndarray, geometry: MarginGeometry) -> np.ndarray:
    """Return how much the margin can change from the middle of each box to its faces, per direction."""
    latitude_nearest_equator = np.maximum(np.abs(middles[:, 0]) - half_widths[:, 0], 0)
    return np.stack(
        [
            geometry.rate_per_ground_angle * half_widths[:, 0],
            geometry.rate_per_ground_angle * half_widths[:, 1] * np.cos(latitude_nearest_equator),
            geometry.rate_per_orbit_angle * half_widths[:, 2],
        ],
        axis=1,
    )


def halve(middles: np.ndarray, half_widths: np.ndarray, change: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cut each box in two across the direction in which the margin can change most."""
    boxes, direction = np.arange(len(middles)), change.argmax(axis=1)
    half_widths = half_widths.copy()
    half_widths[boxes, direction] /= 2
    shift = np.zeros_like(middles)
    shift[boxes, direction] = half_widths[boxes, direction]
    return np.concatenate([middles - shift, middles + shift]), np.tile(half_widths, (2, 1))
