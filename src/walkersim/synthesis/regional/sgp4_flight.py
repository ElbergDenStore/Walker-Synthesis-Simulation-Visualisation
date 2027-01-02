"""How low a regional design gets when it is flown with SGP4 instead of on circles.

The proof is for circles. With SGP4 a satellite swings by some kilometres about its circle, and a design
with a small margin then has gaps. Nothing is proven here: this looks for the worst place and moment of a
day.

**The look.** The highest satellite is looked at from a grid of places, which reaches to the edges of each
strip of the region, at `NUM_MOMENTS` random moments of the day. From the lowest moment of each of the
`NUM_DESCENTS` worst places, place and moment are then moved to where the highest satellite stands lower
still. Without air drag, and with no correction by an engine.

**North and south.** The Earth's unequal halves (J3) make the satellites fly some kilometres higher over the
south than over the north, if the orbits are begun as circles. So a design in the south has more to spare
than its mirror image in the north, `mirrored_orbits`, though on circles they are alike.
"""

import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
from scipy.optimize import minimize

from walkersim._core import CircularOrbit, Propagator, inertial_to_ecef
from walkersim.exact_coverage.region_check import Area, StackOfStrips
from walkersim.geodesy import geodetic_to_ecef
from walkersim.propagation import earth_frame_at, sgp4_propagator
from walkersim.synthesis.regional.designs import RegionalWalker

START = datetime(2025, 6, 1, tzinfo=UTC)
SECONDS_PER_DAY = 86400
LATER_DAY = 30
NUM_MOMENTS, MOMENTS_AT_ONCE = 10_000, 50
PLACES_ACROSS_A_BOX = (9, 9)
"""Places from edge to edge, in latitude and in longitude. A width of 0 has one."""
PLACES_ACROSS_A_STRIP = (2, 5)
"""The same for each strip of a stack."""
NUM_DESCENTS, STEPS_OF_A_DESCENT = 80, 300
FIRST_STEPS = (0.1, 0.1, 5.0)
"""Of a descent: degrees of latitude and of longitude, and seconds."""


def lowest_elevation_deg(
    design: RegionalWalker, region: Area, day: int, in_other_hemisphere: bool = False
) -> float:
    """Return how high the highest satellite stands at the worst place and moment found on a day after
    `START`. With `in_other_hemisphere`, design and region are both mirrored at the equator."""
    orbits = design.orbits
    if in_other_hemisphere:
        orbits, region = mirrored_orbits(orbits), _mirrored(region)
    view = _View(sgp4_propagator(_from_greenwich(orbits), START))
    places_deg, edges_deg = _places_of(region)
    moments_s = SECONDS_PER_DAY * (day + np.sort(np.random.default_rng(4).random(NUM_MOMENTS)))
    sines, at_moments_s = view.lowest_of_each_place(places_deg, moments_s)
    worst = np.argsort(sines)[:NUM_DESCENTS]
    lowest = min(
        view.descended(places_deg[place], float(at_moments_s[place]), edges_deg[place]) for place in worst
    )
    return math.degrees(math.asin(min(lowest, float(sines.min()))))


def mirrored_orbits(orbits: Sequence[CircularOrbit]) -> list[CircularOrbit]:
    """Return orbits on which each satellite is always at the same longitude and the opposite latitude."""
    return [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + math.pi,
            orbit.argument_of_latitude_rad + math.pi,
        )
        for orbit in orbits
    ]


def _mirrored(region: Area) -> StackOfStrips:
    """Return the same longitudes at the opposite latitudes."""
    return StackOfStrips(
        tuple(
            replace(strip, latitude_range_deg=(-strip.latitude_range_deg[1], -strip.latitude_range_deg[0]))
            for strip in reversed(region.strips)
        )
    )


def _from_greenwich(orbits: Sequence[CircularOrbit]) -> list[CircularOrbit]:
    """Return orbits in inertial axes, from orbits whose nodes are counted from Greenwich at `START`."""
    to_earth = inertial_to_ecef(earth_frame_at(START, "equator_of_date"), 0.0)
    greenwich = math.atan2(to_earth[0][1], to_earth[0][0])
    return [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + greenwich,
            orbit.argument_of_latitude_rad,
        )
        for orbit in orbits
    ]


def _places_of(region: Area) -> tuple[np.ndarray, np.ndarray]:
    """Return places `[place, (latitude, longitude)]` and the edges of the strip of each,
    `[place, (first, last), (latitude, longitude)]`, all in degrees."""
    across = PLACES_ACROSS_A_BOX if len(region.strips) == 1 else PLACES_ACROSS_A_STRIP
    places, edges = [], []
    for strip in region.strips:
        ranges_deg = np.array([strip.latitude_range_deg, strip.longitude_range_deg])
        axes = [np.unique(np.linspace(*ends, count)) for ends, count in zip(ranges_deg, across, strict=True)]
        of_strip = np.stack([grid.ravel() for grid in np.meshgrid(*axes)], axis=1)
        places.append(of_strip)
        edges.append(np.tile(ranges_deg.T, (len(of_strip), 1, 1)))
    return np.concatenate(places), np.concatenate(edges)


class _View:
    """The highest satellite, seen from places at moments."""

    def __init__(self, propagator: Propagator) -> None:
        self._propagator = propagator

    def lowest_of_each_place(
        self, places_deg: np.ndarray, moments_s: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return for each place the lowest sine of the elevation of the highest satellite, and when that
        was."""
        lowest, when_s = np.full(len(places_deg), np.inf), np.zeros(len(places_deg))
        for first in range(0, len(moments_s), MOMENTS_AT_ONCE):
            some_s = moments_s[first : first + MOMENTS_AT_ONCE]
            sine = self._highest(places_deg, some_s)
            at = sine.argmin(axis=0)
            is_lower = sine.min(axis=0) < lowest
            lowest = np.where(is_lower, sine.min(axis=0), lowest)
            when_s = np.where(is_lower, some_s[at], when_s)
        return lowest, when_s

    def descended(self, place_deg: np.ndarray, moment_s: float, edges_deg: np.ndarray) -> float:
        """Return the lowest such sine met on the way down from a place and a moment. The place stays between
        the edges of its strip."""

        def sine_at(steps: np.ndarray) -> float:
            moved = steps * FIRST_STEPS
            place = np.clip(place_deg + moved[:2], *edges_deg)
            return float(self._highest(place[None], np.array([moment_s + moved[2]]))[0, 0])

        first = np.vstack([np.zeros(3), np.eye(3)])
        first[1:3] *= np.where(place_deg >= edges_deg[1], -1, 1)[:, None]  # into the strip
        options = {"initial_simplex": first, "maxfev": STEPS_OF_A_DESCENT}
        return float(minimize(sine_at, first[0], method="Nelder-Mead", options=options).fun)

    def _highest(self, places_deg: np.ndarray, moments_s: np.ndarray) -> np.ndarray:
        """Return the sine of the elevation of the highest satellite, `[time, place]`."""
        places_m = geodetic_to_ecef(places_deg[:, 0], places_deg[:, 1])
        latitude, longitude = np.radians(places_deg).T
        up = np.stack(
            [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)],
            axis=1,
        )
        satellites_m = self._propagator.positions_ecef(moments_s)  # [time, satellite, xyz]
        above_m = satellites_m @ up.T - (places_m * up).sum(axis=1)  # [time, satellite, place]
        squares = (satellites_m**2).sum(axis=-1)[..., None] + (places_m**2).sum(axis=1)
        distance_m = np.sqrt(squares - 2 * satellites_m @ places_m.T)
        return (above_m / distance_m).max(axis=1)
