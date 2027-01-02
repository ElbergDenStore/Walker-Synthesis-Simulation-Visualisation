"""How high does a satellite always stand over a region, if the satellites fly on ellipses whose ground track
repeats? Answered with a bound that holds for every place and every moment, not with samples.

    lowest = lowest_elevation(constellation, region)
    lowest.proven_deg        # every place of the region always has a satellite at least this high

**Why this is a search over a box.** Over the turning Earth, the satellites of one repeating track are a
function of one angle, the phase by which every mean anomaly has grown (`ellipse_pattern.py`). So "every
place, always" is a box of latitude, longitude and phase. It is cut into smaller boxes until the bound below
is tight enough.

**The bound.** In the middle of a box a satellite stands at the elevation e, at the distance d. Anywhere in
the box:

- The place is at most p metres from the middle and its vertical is turned by at most w. On the ellipsoid no
  radius of curvature is larger than a^2 / b, 6400 km, so p is at most that times w. Going first along the
  meridian and then along the parallel, w is at most the half width in latitude plus that in longitude times
  the cosine of the latitude nearest to the equator.
- The satellite is at most s metres from where it was, s = (v + A h / 2) h, with h the half width of the
  phase, v its speed over the Earth in the middle and A a limit of its acceleration, all per radian of phase.
  In axes that turn by W = D / R for each radian, the acceleration is at most that along the ellipse, a^3 /
  r^2 at the distance r, plus 2 W times the speed along the ellipse, a sqrt((1 + e cos E) / (1 - e cos E)),
  plus W^2 r. The first two are largest where the satellite comes nearest to the perigee within the box, the
  third where it is farthest from it.
- The direction from the place to the satellite therefore turns by at most arcsin((p + s) / d), and the
  elevation, which is 90 degrees less the angle between that direction and the vertical, changes by at most
  arcsin((p + s) / d) + w.

The highest satellite of any point of the box stands at least as high as the largest e - arcsin((p + s) / d) -
w of all satellites. That is all. The bound needs neither a circle nor equal heights, and it is coarser than
the one of `margin.py`, which makes it slower but leaves less to get wrong.

**What it holds for.** Orbits as `repeating_ellipse.py` describes them: ellipses that keep their shape and
their apogee, in planes that turn steadily, on a track that is held. The pull of the Sun and the Moon and the
small waves of the flattening within each turn are not in it. The rounding of double precision, about 1e-12
degrees, is left out.
"""

import math
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.ellipse_pattern import Layout, places_at
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import (
    RepeatingEllipse,
    eccentric_anomaly_rad,
    positions_over_earth_m,
    velocities_over_earth_m,
)

LARGEST_CURVATURE_m = EARTH_RADIUS_EQUATOR_m / (1 - EARTH_FLATTENING)
"""The radius of curvature of the ellipsoid at the poles, a^2 / b. No other is larger."""
FIRST_BOX_WIDTH_deg = (6.0, 6.0, 5.0)
"""Latitude, longitude and phase; affects only the speed."""
POINTS_PER_BATCH = 20_000
MAX_POINTS = 20_000_000
"""Where the search gives up. What it has proven until then is returned."""


FINEST_TOLERANCE_deg = 1e-5
"""With a limit asked for: how near the lowest elevation may be to it before the answer stays open."""


class EllipseConstellation(NamedTuple):
    """Satellites on ellipses of one shape that repeat one track."""

    ellipse: RepeatingEllipse
    nodes_deg: tuple[float, ...]
    """Of each satellite: longitude over the Earth of its northward crossing of the equator, at phase 0."""
    mean_anomalies_deg: tuple[float, ...]
    """Of each satellite at phase 0."""
    repeats_after_deg: float
    """The phase after which the picture over the Earth is the same, with satellites in each other's
    places."""

    @property
    def num_sats(self) -> int:
        """Satellites of the whole constellation."""
        return len(self.nodes_deg)

    def positions_m(self, phase_rad: np.ndarray) -> np.ndarray:
        """Return the Earth-fixed positions `[phase, satellite, xyz]` at phases `[phase]`."""
        return positions_over_earth_m(*self._orbits_at(phase_rad))

    def velocities_m(self, phase_rad: np.ndarray) -> np.ndarray:
        """Return how fast they move over the Earth, in metres per radian of phase, in the same shape."""
        return velocities_over_earth_m(self.ellipse.track, *self._orbits_at(phase_rad))

    def _orbits_at(self, phase_rad: np.ndarray) -> tuple[float | np.ndarray, ...]:
        """Return the arguments of `positions_over_earth_m`; the last two are `[phase, satellite]`."""
        phase = np.asarray(phase_rad)[:, np.newaxis]
        ellipse = self.ellipse
        return (
            ellipse.semi_major_axis_m,
            ellipse.eccentricity,
            math.radians(ellipse.inclination_deg),
            math.radians(ellipse.argument_of_perigee_deg),
            np.radians(self.nodes_deg) - ellipse.track.days_per_turn * phase,
            np.radians(self.mean_anomalies_deg) + phase,
        )


def regular_constellation(
    ellipse: RepeatingEllipse, layout: Layout, first_node_deg: float
) -> EllipseConstellation:
    """Return the satellites of a layout, the first plane with its node at `first_node_deg`."""
    nodes, anomalies = layout.nodes_and_anomalies_rad()
    return EllipseConstellation(
        ellipse,
        tuple((first_node_deg + np.degrees(nodes)).tolist()),
        tuple(np.degrees(anomalies).tolist()),
        math.degrees(layout.phases_rad(ellipse.track)),
    )


class LowestElevation(NamedTuple):
    """The worst place and phase, angles in degrees."""

    proven_deg: float
    """Every place of the region always has a satellite at least this high."""
    seen_deg: float
    """How high the highest satellite stands at the place and phase below. The true lowest elevation lies
    between the two."""
    latitude_deg: float
    longitude_deg: float
    phase_deg: float
    num_points: int


def lowest_elevation(
    constellation: EllipseConstellation,
    region: Region,
    tolerance_deg: float = 0.01,
    stop_below_deg: float | None = None,
) -> LowestElevation:
    """Return the lowest elevation at which the highest satellite ever stands, to within the tolerance.

    With `stop_below_deg` it is enough to know whether that is below this elevation: the search ends with a
    place and phase where it is, and then proves nothing (`proven_deg` is -90), or with `proven_deg` at or
    above the limit. `region.min_elevation_deg` plays no part. A bound that is not a number is an
    ArithmeticError.
    """
    ranges = np.array(
        [region.latitude_range_deg, region.longitude_range_deg, (0.0, constellation.repeats_after_deg)]
    )
    middles, half_widths = _first_boxes(ranges)
    seen_deg, worst, proven_deg, num_points = np.inf, middles[0], np.inf, 0
    while len(middles):
        next_middles, next_widths = [], []
        for first in range(0, len(middles), POINTS_PER_BATCH):
            batch = slice(first, first + POINTS_PER_BATCH)
            elevation_deg, bound_deg, change_deg = _bounds(constellation, middles[batch], half_widths[batch])
            if not np.isfinite(bound_deg).all():
                raise ArithmeticError("a bound of the elevation is not a number, so nothing is proven")
            num_points += len(elevation_deg)
            if elevation_deg.min() < seen_deg:
                seen_deg, worst = float(elevation_deg.min()), middles[batch][elevation_deg.argmin()]
            drop_above_deg = seen_deg - tolerance_deg
            if stop_below_deg is not None:
                if seen_deg < stop_below_deg:
                    return LowestElevation(-90.0, seen_deg, *worst.tolist(), num_points)
                drop_above_deg = min(stop_below_deg, seen_deg - FINEST_TOLERANCE_deg)
            is_open = bound_deg < drop_above_deg
            if num_points > MAX_POINTS:
                is_open[:] = False
            proven_deg = min(proven_deg, bound_deg[~is_open].min(initial=np.inf))
            halves = _halve(middles[batch][is_open], half_widths[batch][is_open], change_deg[is_open])
            next_middles.append(halves[0])
            next_widths.append(halves[1])
        middles, half_widths = np.concatenate(next_middles), np.concatenate(next_widths)
    return LowestElevation(float(proven_deg), seen_deg, *worst.tolist(), num_points)


def _bounds(
    constellation: EllipseConstellation, middles_deg: np.ndarray, half_widths_deg: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return for each box the elevation of the highest satellite in its middle, the elevation that some
    satellite keeps in the whole box, and what each of the three directions adds to that difference, all in
    degrees."""
    latitude, longitude, phase = np.radians(middles_deg).T
    half_latitude, half_longitude, half_phase = np.radians(half_widths_deg).T
    places = places_at(latitude, longitude)
    satellites = constellation.positions_m(phase)
    line = satellites - places.positions_m.T[:, np.newaxis]
    range_m = np.linalg.norm(line, axis=-1)
    sine = (line * places.up.T[:, np.newaxis]).sum(axis=-1) / range_m
    elevation = np.arcsin(np.clip(sine, -1, 1))

    nearest_equator = np.maximum(np.abs(latitude) - half_latitude, 0)
    half_longitude = half_longitude * np.cos(nearest_equator)
    turn = (half_latitude + half_longitude)[:, np.newaxis]
    moves_m = largest_moves_m(constellation, phase, half_phase)
    share = (LARGEST_CURVATURE_m * turn + moves_m) / range_m
    change = np.where(share < 1, np.arcsin(np.minimum(share, 1)), np.pi) + turn
    bound = elevation - change

    best = bound.argmax(axis=1)
    boxes = np.arange(len(best))
    of_place = 1 + LARGEST_CURVATURE_m / range_m[boxes, best]
    parts = np.stack(
        [half_latitude * of_place, half_longitude * of_place, moves_m[boxes, best] / range_m[boxes, best]],
        axis=1,
    )
    return np.degrees(elevation.max(axis=1)), np.degrees(bound[boxes, best]), parts


def largest_moves_m(
    constellation: EllipseConstellation, phase: np.ndarray, half_phase: np.ndarray
) -> np.ndarray:
    """Return how far over the Earth each satellite can get from where it is at `phase` while the phase
    changes by at most `half_phase`, in metres, `[box, satellite]`."""
    eccentricity, axis_m = constellation.ellipse.eccentricity, constellation.ellipse.semi_major_axis_m
    half = half_phase[:, np.newaxis]
    anomaly = np.radians(constellation.mean_anomalies_deg) + phase[:, np.newaxis]
    from_perigee = np.abs((anomaly + np.pi) % (2 * np.pi) - np.pi)
    nearest, farthest = np.maximum(from_perigee - half, 0), np.minimum(from_perigee + half, np.pi)
    at_nearest = eccentricity * np.cos(eccentric_anomaly_rad(nearest, eccentricity))
    at_farthest = eccentricity * np.cos(eccentric_anomaly_rad(farthest, eccentricity))

    earth_turns = constellation.ellipse.track.days_per_turn
    acceleration_m = axis_m * (
        1 / (1 - at_nearest) ** 2
        + 2 * earth_turns * np.sqrt((1 + at_nearest) / (1 - at_nearest))
        + earth_turns**2 * (1 - at_farthest)
    )
    speed_m = np.linalg.norm(constellation.velocities_m(phase), axis=-1)
    return (speed_m + acceleration_m * half / 2) * half


def _first_boxes(ranges_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return middles and half widths `[box, (latitude, longitude, phase)]` that fill the ranges."""
    widths = np.diff(ranges_deg, axis=1)[:, 0]
    counts = np.maximum(np.ceil(widths / FIRST_BOX_WIDTH_deg), 1).astype(int)
    half_width = widths / counts / 2
    axes = [
        first + (2 * np.arange(count) + 1) * half
        for first, count, half in zip(ranges_deg[:, 0], counts, half_width, strict=True)
    ]
    middles = np.stack([axis.ravel() for axis in np.meshgrid(*axes, indexing="ij")], axis=1)
    return middles, np.tile(half_width, (len(middles), 1))


def _halve(middles: np.ndarray, half_widths: np.ndarray, change: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cut each box in two across the direction that adds most to its bound."""
    boxes, direction = np.arange(len(middles)), change.argmax(axis=1)
    half_widths = half_widths.copy()
    half_widths[boxes, direction] /= 2
    shift = np.zeros_like(middles)
    shift[boxes, direction] = half_widths[boxes, direction]
    return np.concatenate([middles - shift, middles + shift]), np.concatenate([half_widths, half_widths])
