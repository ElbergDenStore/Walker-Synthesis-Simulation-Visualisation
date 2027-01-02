"""Two second opinions on any design for a region or a band: the circles again with other code, and a flight
with SGP4."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import takewhile

import numpy as np

from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation
from walkersim.exact_coverage.exact_check import mean_motion_rad_s
from walkersim.exact_coverage.region_check import Region
from walkersim.geodesy import geodetic_to_ecef
from walkersim.synthesis.regional.sgp4_flight import lowest_elevation_deg

NUM_PLACES, NUM_MOMENTS, MOMENTS_AT_ONCE = 200, 10_000, 250
DAYS = (0, 7, 14, 21, 30)
"""On which the flight with SGP4 is looked at."""


@dataclass(frozen=True)
class Flown:
    """A design flown with SGP4 and never corrected."""

    spare_deg: dict[int, float]
    """For each of `DAYS`: by how much the highest satellite stands above the minimum elevation at the lowest
    point found (`sgp4_flight.py`). Negative: a gap."""

    @property
    def last_day(self) -> int | None:
        """The last of `DAYS` up to which no gap was found on any of them. None if there was one on the
        first."""
        without_gap = list(takewhile(lambda day: self.spare_deg[day] >= 0, DAYS))
        return without_gap[-1] if without_gap else None


@dataclass(frozen=True)
class _Orbits:
    """What `lowest_elevation_deg` asks of a design."""

    orbits: Sequence[CircularOrbit]


def flown_with_sgp4(orbits: Sequence[CircularOrbit], region: Region) -> Flown:
    """Fly a design for 30 days and look for its lowest point on each of `DAYS`."""
    return Flown(
        {day: lowest_elevation_deg(_Orbits(orbits), region, day) - region.min_elevation_deg for day in DAYS}
    )


def uncovered_samples_of(
    orbits: Sequence[CircularOrbit], days_per_turn: Sequence[float], turns: int, region: Region
) -> int:
    """Return how many of `NUM_PLACES` x `NUM_MOMENTS` samples see no satellite. The arguments are those of
    `elevations_of_highest`."""
    elevations = elevations_of_highest(orbits, days_per_turn, turns, region, NUM_PLACES, NUM_MOMENTS)
    return int((elevations < np.radians(region.min_elevation_deg)).sum())


def elevations_of_highest(
    orbits: Sequence[CircularOrbit],
    days_per_turn: Sequence[float],
    turns: int,
    region: Region,
    num_places: int,
    num_moments: int,
) -> np.ndarray:
    """Return how high the highest satellite stands, in radians, `[moment, place]`, at random places and at
    random moments while the first satellite makes so many turns. Half of the places lie on the northern or
    southern edge.

    `days_per_turn` says for each satellite how far the Earth turns under its plane for each degree that it
    moves, which is how locked shells are held together. The positions are those of the two-body propagator,
    and the elevation is counted from the vertical of the place, so no formula is shared with the exact
    check."""
    random = np.random.default_rng(1)
    latitude_deg = random.uniform(*region.latitude_range_deg, num_places)
    latitude_deg[0::4], latitude_deg[1::4] = region.latitude_range_deg
    longitude_deg = random.uniform(*region.longitude_range_deg, num_places)
    places_m = geodetic_to_ecef(latitude_deg, longitude_deg)
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    earth_turned = np.sort(random.uniform(0, 2 * np.pi * turns * days_per_turn[0], num_moments))
    shells: dict[tuple[float, float], list[CircularOrbit]] = {}
    for orbit, rate in zip(orbits, days_per_turn, strict=True):
        shells.setdefault((orbit.radius_m, rate), []).append(orbit)
    highest = np.full((num_moments, num_places), -1.0)
    for (radius_m, rate), members in shells.items():
        turning_rad_s = rate * mean_motion_rad_s(radius_m)
        propagator = KeplerCpu(members, UniformRotation(0.0, turning_rad_s))
        for first in range(0, num_moments, MOMENTS_AT_ONCE):
            some = slice(first, first + MOMENTS_AT_ONCE)
            satellites_m = propagator.positions_ecef(earth_turned[some] / turning_rad_s)
            sight_m = satellites_m[:, :, None] - places_m  # [time, satellite, place, xyz]
            sine = (sight_m * up).sum(axis=-1) / np.linalg.norm(sight_m, axis=-1)
            highest[some] = np.maximum(highest[some], sine.max(axis=1))
    return np.arcsin(highest)
