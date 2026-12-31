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
lowest margin to within a tolerance, for every point and every phase, not only for the ones evaluated. A
gap, once met, needs no proof, so a search that only asks whether there is one ends there. The only thing the
proof leaves out is the rounding of double precision, about 1e-14 against margins of 1e-5 and more.

**A failed computation proves nothing.** Every comparison with a NaN is false, so a box whose bound is NaN
would be dropped like one that is covered. A margin or a bound that is not a finite number is therefore an
error, whatever its cause.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.exact_coverage.margin import MarginGeometry, ellipsoid_point, require_finite

FIRST_BOX_WIDTH = np.radians([3.0, 6.0, 3.0])
"""Latitude, longitude and phase; affects only the speed."""
POINTS_PER_BATCH = 4096
POINTS_IN_FIRST_BATCH = 512
POINTS_OF_FIRST_LOOK = 64
"""Enough to meet the gaps of 19 of 20 designs that a search for the smallest one rejects."""
RESOLUTION = np.radians(1e-7)
"""A centimetre on the ground. A lowest margin between 0 and this is not told apart from a gap."""
MAX_POINTS = 2_000_000
"""Where a search gives up. An ordinary design takes about 10 000 points. Many more are needed only if the
margin is the same along a whole curve of places and times, as under a single plane above the equator."""
PAIRS_PER_BLOCK = 65_536
"""Points times satellites that are computed at once. They fit in the processor's cache, and NumPy's matrix
product uses one thread for so few, so designs can be checked side by side."""


class Pattern:
    """All satellites of one shell, as a function of the phase. Orbits of several heights are a ValueError:
    they turn at several rates, so no single phase describes them."""

    def __init__(self, orbits: Sequence[CircularOrbit], inertial_to_earth: np.ndarray) -> None:
        """`inertial_to_earth` is the rotation `[3, 3]` to axes of which the third is the Earth's axis."""
        radius_m = np.array([orbit.radius_m for orbit in orbits])
        if radius_m.min() < radius_m.max():
            raise ValueError(
                f"the orbits of a pattern need one height, not radii from {radius_m.min():.15g} to "
                f"{radius_m.max():.15g} m"
            )
        node = np.array([orbit.ascending_node_rad for orbit in orbits])
        inclination = np.array([orbit.inclination_rad for orbit in orbits])
        along_orbit = np.array([orbit.argument_of_latitude_rad for orbit in orbits])
        to_node = np.array([np.cos(node), np.sin(node), np.zeros_like(node)])
        to_highest = np.array(
            [-np.cos(inclination) * np.sin(node), np.cos(inclination) * np.cos(node), np.sin(inclination)]
        )
        now = np.cos(along_orbit) * to_node + np.sin(along_orbit) * to_highest
        quarter_orbit_later = -np.sin(along_orbit) * to_node + np.cos(along_orbit) * to_highest

        self.orbit_radius_m = float(radius_m.max())  # NaN if any is, which `find_worst_point` refuses
        # Unit vectors [xyz, satellite]. At phase t the direction is now cos t + quarter_orbit_later sin t.
        self._now = inertial_to_earth @ now
        self._quarter_orbit_later = inertial_to_earth @ quarter_orbit_later

    def highest_satellite(self, points: np.ndarray) -> np.ndarray:
        """Return the sine of the elevation of the highest satellite, `[point]`.

        `points` are `[point, (latitude, longitude, phase)]` in radians.
        """
        points_per_block = max(PAIRS_PER_BLOCK // self._now.shape[1], 1)
        blocks = [points[i : i + points_per_block] for i in range(0, len(points), points_per_block)]
        return np.concatenate([self._sin_elevations(block).max(axis=1) for block in blocks])

    def _sin_elevations(self, points: np.ndarray) -> np.ndarray:
        """Return the sine of the elevation of every satellite, `[point, satellite]`."""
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
        return (up_to_satellite_m - user_up_m) / slant_range_m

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
    elevation: float
    """Of the satellite that stands highest there."""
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
    """Return the point of lowest margin within the ranges (radians). A single phase is a range of width 0.

    The answer is for these ranges only. Whoever wants it for every longitude and all time owes ranges that
    stand for them, which is not checked: phases as wide as 360 degrees / S, after which the pattern of S
    satellites per plane repeats, and all longitudes, or as many as the symmetry of the pattern allows
    (`exact_check.longitudes_to_search`).

    `geometry` must be for the orbit radius of the pattern, and for latitudes that include those searched. If
    not, its rates are those of another problem, and that is a ValueError.

    The margin is at most `tolerance` above the true lowest one. With `stop_at_gap` that is so only if every
    point is covered, and the lower bound is then not negative, unless the lowest margin is below
    `RESOLUTION`: whether there is a gap then stays open. Otherwise the first uncovered point met is returned,
    which need not be the worst.

    A search that would take more than `MAX_POINTS` ends early. What it returns is as true, but the lower
    bound is then further below the margin than asked for.

    A range that does not ascend is a ValueError, a margin or a bound that is not a finite number an
    ArithmeticError.
    """
    ranges = np.array([latitude_range, longitude_range, phase_range])
    if not (ranges[:, 0] <= ranges[:, 1]).all():
        raise ValueError(f"a range of latitude, longitude or phase does not ascend: {ranges.tolist()}")
    geometry.require_match(pattern.orbit_radius_m, latitude_range)
    lowest = _LowestSoFar(pattern, geometry, stop_at_gap)
    lowest.look_at(first_look(tuple(ranges.ravel())))
    if lowest.is_the_answer:
        return lowest.as_worst_point(geometry.lowest_margin)

    middles, half_widths = first_boxes(ranges)
    lower_bound = kept_bound = np.inf
    while len(middles):
        if lowest.num_points + len(middles) > MAX_POINTS:
            return lowest.as_worst_point(min(lower_bound, kept_bound))
        kept_middles, kept_widths, kept_bound = [], [], np.inf
        for batch in batches(len(middles)):
            margin = lowest.look_at(middles[batch])
            if lowest.is_the_answer:
                return lowest.as_worst_point(geometry.lowest_margin)

            change = largest_change(middles[batch], half_widths[batch], geometry)
            box_bound = margin - np.hypot(change[:, 0], change[:, 1]) - change[:, 2]
            require_finite("the lower bound of a box", box_bound)
            drop_above = lowest.margin - tolerance
            if stop_at_gap:
                # Only a box whose bound is below 0 can hold a gap. Others are kept just to bring the lower
                # bound to within `tolerance` of the lowest margin. But if that margin is 0 or a hair above,
                # the bound of the box around it stays below 0 however small the box gets. Such a box is
                # dropped once its bound is within RESOLUTION of the lowest margin found. The lower bound
                # then stays negative, which means undecided.
                drop_above = min(max(drop_above, 0.0), lowest.margin - RESOLUTION)
            is_kept = box_bound < drop_above
            lower_bound = min(lower_bound, box_bound[~is_kept].min(initial=np.inf))
            kept_bound = min(kept_bound, box_bound[is_kept].min(initial=np.inf))
            halves = halve(middles[batch][is_kept], half_widths[batch][is_kept], change[is_kept])
            kept_middles.append(halves[0])
            kept_widths.append(halves[1])
        middles, half_widths = np.concatenate(kept_middles), np.concatenate(kept_widths)
    return lowest.as_worst_point(lower_bound)


class _LowestSoFar:
    """The point of lowest margin among all that a search has looked at."""

    def __init__(self, pattern: Pattern, geometry: MarginGeometry, stop_at_gap: bool) -> None:
        self._pattern, self._geometry, self._stop_at_gap = pattern, geometry, stop_at_gap
        self._sin_elevation = np.inf
        self._point = np.zeros(3)
        self.num_points = 0
        self.margin = np.inf

    def look_at(self, points: np.ndarray) -> np.ndarray:
        """Return the margin of every point, and remember the lowest one."""
        sin_elevation = self._pattern.highest_satellite(points)
        margin = self._geometry.margin(sin_elevation)
        require_finite("the margin of a point", margin)
        self.num_points += len(points)
        worst = sin_elevation.argmin()
        if sin_elevation[worst] < self._sin_elevation:
            self._sin_elevation, self.margin = float(sin_elevation[worst]), float(margin[worst])
            self._point = points[worst]
        return margin

    @property
    def is_the_answer(self) -> bool:
        """Whether no other point can matter, because a gap was asked for and met."""
        return self._stop_at_gap and self.margin < 0

    def as_worst_point(self, lower_bound: float) -> WorstPoint:
        """Return the point with what the search has proven."""
        require_finite("the lower bound of all margins", lower_bound)
        elevation = float(np.arcsin(np.clip(self._sin_elevation, -1, 1)))
        return WorstPoint(self.margin, lower_bound, *self._point.tolist(), elevation, self.num_points)


@lru_cache(maxsize=64)
def first_look(ranges: tuple[float, ...]) -> np.ndarray:
    """Return `[point, (latitude, longitude, phase)]`, spread at random, to look at before all boxes.

    A third of them lie on the southern edge of the zone and a third on the northern one, because that is
    where most designs that are too small have a gap. `ranges` holds first and last latitude, longitude and
    phase.
    """
    first, last = np.reshape(ranges, (3, 2)).T
    points = first + np.random.default_rng(0).random((POINTS_OF_FIRST_LOOK, 3)) * (last - first)
    points[0::3, 0] = first[0]
    points[1::3, 0] = last[0]
    return points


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
