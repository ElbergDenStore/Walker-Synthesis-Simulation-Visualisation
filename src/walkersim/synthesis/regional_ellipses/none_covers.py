"""Does any orbit of a family let one layout serve a region? An orbit that does, or the proof that there is
none.

The open numbers of a layout are the eccentricity, the inclination, the argument of perigee and the longitude
of the first node. All their values together are cut into boxes. For each box the orbit in its middle is flown
past a list of *witnesses*, places with a phase, and one is looked for at which *every* satellite stands so
low that it stays below the minimum elevation for every orbit of the box. If there is one, the whole box is
ruled out.

If all witnesses are served by the orbit in the middle, its own worst place and phase are looked for
(`ellipse_check.py`). Either the orbit is proven to serve the region, and the search is over. Or the place and
phase of its gap become one more witness. Otherwise the box is halved. So the list grows where the difficult
orbits are, and stays short: some tens of witnesses are usually enough, where a grid of places and phases has
thousands.

**How far a satellite can move within a box**, at a fixed phase, if its four numbers change by at most he, hi,
hw and hg from the middle:

- Inclination, perigee and node turn the orbit about the Earth's centre, by at most hi + hw + hg together. A
  satellite at the distance r moves by at most r times that.
- The eccentricity changes the place in the plane. With E the eccentric anomaly, k = 1 - e cos E and b =
  sqrt(1 - e^2), a fixed mean anomaly gives

      d/de (cos E - e) = -(1 + sin^2 E / k),      d/de (b sin E) = sin E (cos E - e) / (b k),

  the second at most |sin E| / b, because (cos E - e) / k is a cosine too. E moves from one end of the box to
  the other without turning back (dE/de = sin E / k never changes its sign at a fixed mean anomaly), so its
  values at the two ends bound sin E and k.
- The semi-major axis follows from eccentricity and inclination. Only the flattening makes it change
  (`largest_change_of_axis`).

**From there to the elevation.** If a satellite at the distance d from a place moves by at most s, the
direction to it turns by at most arcsin(s / d). The elevation is 90 degrees less the angle between that
direction and the vertical, so it changes by no more than that. This holds on the ellipsoid as on a sphere.
"""

import math
from typing import NamedTuple

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import (
    Layout,
    Orbits,
    Places,
    places_at,
    places_in,
    satellites_m,
)
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import EARTH_J2
from walkersim.geometry.repeating_ellipse import (
    RepeatingEllipse,
    eccentric_anomaly_rad,
    repeating_semi_major_axis_m,
)
from walkersim.geometry.repeating_track import RepeatingTrack

ROUNDING_deg = 1e-9
"""Far above the rounding of double precision in an elevation."""
FIRST_WITNESSES, TRIED_FIRST = 48, 12
ELEMENTS_PER_BATCH = 200_000
"""Elevations calculated at once; affects only the speed."""
MOST_BOXES = 8_000
"""Where one layout is left open, if not asked otherwise. Most take some hundreds or thousands."""
FEEDBACK = 1.1
"""The flattening's rates depend on the semi-major axis that they change. That multiplies the change by 1 / (1
- x), where x is below 0.01 for perigees above 300 km."""


class Settled(NamedTuple):
    """What became of one layout within one table of limits."""

    serving: np.ndarray | None
    """An orbit that is proven to serve the region, as a row of `Orbits`, or None."""
    is_settled: bool
    """Whether there is one, or every orbit is shown to leave a gap. False if the limit of boxes was met."""
    num_boxes: int


def settle(
    track: RepeatingTrack,
    layout: Layout,
    region: Region,
    limits: np.ndarray,
    most_boxes: int = MOST_BOXES,
) -> Settled:
    """Find an orbit within `limits` that serves the region, or rule all of them out.

    `limits` are `[(eccentricity, inclination, argument of perigee, first node), (first, last)]`, angles in
    radians. A number of which both are the same stays fixed.
    """
    witnesses = _Witnesses(track, layout, region)
    middles = np.asarray(limits, dtype=float).mean(axis=1)[np.newaxis]
    half_widths = (np.diff(limits, axis=1)[:, 0] / 2)[np.newaxis]
    num_boxes = 0
    while len(middles):  # the last boxes first, so that few are kept at a time
        batch = witnesses.boxes_at_once
        taken, taken_widths = middles[-batch:], half_widths[-batch:]
        middles, half_widths = middles[:-batch], half_widths[:-batch]
        num_boxes += len(taken)
        if num_boxes > most_boxes:
            return Settled(None, False, num_boxes)
        is_open, is_served = witnesses.look_at(taken, taken_widths)
        if is_served.any():
            orbit = taken[is_served][0]
            if witnesses.add_gap_of(orbit):
                middles = np.concatenate([middles, taken[is_open]])  # they meet the new witness next
                half_widths = np.concatenate([half_widths, taken_widths[is_open]])
                continue
            return Settled(orbit, True, num_boxes)
        halves = _halve(taken[is_open], taken_widths[is_open])
        middles = np.concatenate([middles, halves[0]])
        half_widths = np.concatenate([half_widths, halves[1]])
    return Settled(None, True, num_boxes)


class _Witnesses:
    """Places with a phase at which orbits of one layout are tried."""

    def __init__(self, track: RepeatingTrack, layout: Layout, region: Region) -> None:
        self._track, self._layout, self._region = track, layout, region
        self._whole = layout.phases_rad(track)
        random = np.random.default_rng(0)
        corners = places_in(region, 3, 3)
        places = random.integers(corners.up.shape[1], size=FIRST_WITNESSES)
        self._places = Places(corners.positions_m[:, places], corners.up[:, places])
        self._phase = random.uniform(0, self._whole, FIRST_WITNESSES)
        self._num_ruled_out = np.zeros(FIRST_WITNESSES)

    @property
    def boxes_at_once(self) -> int:
        """How many boxes to look at together."""
        return max(1, ELEMENTS_PER_BATCH // (self._layout.num_sats * len(self._phase)))

    def look_at(self, middles: np.ndarray, half_widths: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return for each box whether it is not ruled out, and whether the orbit in its middle serves all
        witnesses. Those that ruled out most boxes so far are tried first."""
        in_order = np.argsort(-self._num_ruled_out, kind="stable")
        is_open = np.ones(len(middles), dtype=bool)
        is_served = np.ones(len(middles), dtype=bool)
        for some in (in_order[:TRIED_FIRST], in_order[TRIED_FIRST:]):
            left = np.flatnonzero(is_open)
            if not len(left):
                break
            in_middle_deg, in_box_deg = self._elevations(middles[left], half_widths[left], some)
            leaves_gap = in_box_deg < self._region.min_elevation_deg - ROUNDING_deg
            np.add.at(self._num_ruled_out, some[leaves_gap.argmax(axis=1)], leaves_gap.any(axis=1))
            is_open[left] = ~leaves_gap.any(axis=1)
            is_served[left] &= (in_middle_deg >= self._region.min_elevation_deg).all(axis=1)
        return is_open, is_served & is_open

    def _elevations(
        self, middles: np.ndarray, half_widths: np.ndarray, some: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return two elevations in degrees, `[box, witness]`: of the highest satellite for the orbit in the
        middle, and one that no satellite exceeds for any orbit of the box."""
        phase, up = self._phase[some], self._places.up[:, some].T
        satellites = satellites_m(self._track, self._layout, Orbits(*middles.T), phase)
        line_m = satellites - self._places.positions_m[:, some].T
        range_m = np.linalg.norm(line_m, axis=-1)
        elevation = np.arcsin(np.clip((line_m * up).sum(axis=-1) / range_m, -1, 1))
        distance_m = np.linalg.norm(satellites, axis=-1)
        moves_m = largest_moves_m(self._track, self._layout, phase, middles, half_widths, distance_m)
        share = moves_m / range_m
        turn = np.where(share < 1, np.arcsin(np.minimum(share, 1)), np.pi)
        return np.degrees(elevation.max(axis=1)), np.degrees((elevation + turn).max(axis=1))

    def add_gap_of(self, orbit: np.ndarray) -> bool:
        """Add the worst place and phase of an orbit to the witnesses if it is a gap. False if the orbit is
        proven to have none."""
        eccentricity, *angles = orbit.tolist()
        ellipse = RepeatingEllipse(self._track, eccentricity, *np.degrees(angles[:2]).tolist())
        constellation = regular_constellation(ellipse, self._layout, math.degrees(angles[2]))
        worst = lowest_elevation(constellation, self._region, stop_below_deg=self._region.min_elevation_deg)
        if worst.proven_deg >= self._region.min_elevation_deg:
            return False
        latitude, longitude, phase = np.radians(
            [[worst.latitude_deg], [worst.longitude_deg], [worst.phase_deg]]
        )
        place = places_at(latitude, longitude)
        self._places = Places(
            *(np.concatenate([old, new], axis=1) for old, new in zip(self._places, place, strict=True))
        )
        self._phase = np.append(self._phase, phase)
        self._num_ruled_out = np.append(self._num_ruled_out, self._num_ruled_out.max() + 1)
        return True


def largest_moves_m(
    track: RepeatingTrack,
    layout: Layout,
    phase: np.ndarray,
    middles: np.ndarray,
    half_widths: np.ndarray,
    distance_m: np.ndarray,
) -> np.ndarray:
    """Return how far each satellite can be from where it is for the middle of its box, `[box, satellite,
    phase]`, given its distance from the Earth's centre there, of the same shape."""
    _, anomaly = layout.nodes_and_anomalies_rad()
    mean_anomaly = anomaly[:, np.newaxis] + phase
    eccentricity = middles[:, 0, np.newaxis, np.newaxis]
    change = half_widths[:, 0, np.newaxis, np.newaxis]
    lowest, highest = np.maximum(eccentricity - change, 0), eccentricity + change
    axis_m = repeating_semi_major_axis_m(track, middles[:, 0], np.degrees(middles[:, 1]))[
        :, np.newaxis, np.newaxis
    ]
    axis_change_m = largest_change_of_axis(
        track, axis_m, highest, change, half_widths[:, 1, np.newaxis, np.newaxis]
    )

    shape_rate = 0.0
    if half_widths[:, 0].any():
        ends = np.stack(
            [eccentric_anomaly_rad(mean_anomaly, lowest), eccentric_anomaly_rad(mean_anomaly, highest)]
        )
        sine, cosine = np.sin(ends), np.cos(ends)
        passes_quarter = cosine[0] * cosine[1] <= 0
        sine_squared = np.where(passes_quarter, 1.0, (sine**2).max(axis=0))
        distance_ratio = 1 - highest * np.maximum(cosine.max(axis=0), 0)
        shape_rate = np.hypot(1 + sine_squared / distance_ratio, np.sqrt(sine_squared / (1 - highest**2)))
    in_plane_m = (axis_m + axis_change_m) * shape_rate * change + axis_change_m * (1 + highest)
    turned = half_widths[:, 1:].sum(axis=1)[:, np.newaxis, np.newaxis]
    return in_plane_m + (distance_m + in_plane_m) * turned


def largest_change_of_axis(
    track: RepeatingTrack,
    axis_m: np.ndarray,
    highest_eccentricity: np.ndarray,
    eccentricity_change: np.ndarray,
    inclination_change: np.ndarray,
) -> np.ndarray:
    """Return how far the semi-major axis can move if eccentricity and inclination change by so much.

    With K = J2 (Re / (a (1 - e^2)))^2 and n the mean motion, the node moves at most 3/2 K n, which changes
    with the inclination by at most that per radian and with the eccentricity by 4 e / (1 - e^2) times that.
    The track passes it on to n multiplied by R / D. For a circle the crossing of the equator also moves, by
    at most 15/4 K n per radian. And a falls by 2/3 of the relative change of n.
    """
    flattening = EARTH_J2 * (EARTH_RADIUS_EQUATOR_m / (axis_m * (1 - highest_eccentricity**2))) ** 2
    of_node = 1.5 * track.turns / track.days * flattening
    of_node = of_node * (
        inclination_change + 4 * highest_eccentricity / (1 - highest_eccentricity**2) * eccentricity_change
    )
    of_equator = 3.75 * flattening * inclination_change
    return FEEDBACK * 2 / 3 * axis_m * (of_node + of_equator)


def _halve(middles: np.ndarray, half_widths: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cut each box in two across the number that can move a satellite most."""
    weights = np.array([2.0, 1.0, 1.0, 1.0])  # near the apogee, eccentricity moves it 1 to 2 semi-major axes
    boxes, widest = np.arange(len(middles)), (half_widths * weights).argmax(axis=1)
    half_widths = half_widths.copy()
    half_widths[boxes, widest] /= 2
    shift = np.zeros_like(middles)
    shift[boxes, widest] = half_widths[boxes, widest]
    return np.concatenate([middles - shift, middles + shift]), np.concatenate([half_widths, half_widths])
