"""Two second opinions on any design for a region or a band: the circles again with other code, and a flight
with SGP4."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation
from walkersim.exact_coverage.exact_check import mean_motion_rad_s
from walkersim.exact_coverage.region_check import Region
from walkersim.geodesy import geodetic_to_ecef
from walkersim.synthesis.regional.savings import lowest_elevation_deg

NUM_PLACES, NUM_MOMENTS, MOMENTS_AT_ONCE = 200, 10_000, 250
DAYS = (0, 1, 2, 3, 5, 7, 10, 14, 21, 30)
"""On which the flight with SGP4 is looked at."""


@dataclass(frozen=True)
class Flown:
    """A design flown with SGP4 and never corrected."""

    spare_deg: float
    """By how much the highest satellite stands above the minimum elevation at the worst moment met on the
    first day. Negative: a gap."""
    last_day: int | None
    """The last of `DAYS` up to which no gap was met on any of them. None if there was one on the first."""


@dataclass(frozen=True)
class _Orbits:
    """What `lowest_elevation_deg` asks of a design."""

    orbits: Sequence[CircularOrbit]


def flown_with_sgp4(orbits: Sequence[CircularOrbit], region: Region) -> Flown:
    """Fly a design for up to 30 days and look at random moments of some of them."""
    last_day, first_spare_deg = None, 0.0
    for day in DAYS:
        spare_deg = lowest_elevation_deg(_Orbits(orbits), region, day) - region.min_elevation_deg
        if day == 0:
            first_spare_deg = spare_deg
        if spare_deg < 0:
            break
        last_day = day
    return Flown(first_spare_deg, last_day)


def uncovered_samples_of(
    orbits: Sequence[CircularOrbit], days_per_turn: Sequence[float], turns: int, region: Region, seed: int = 1
) -> int:
    """Return how many of `NUM_PLACES` x `NUM_MOMENTS` samples see no satellite while the first one makes so
    many turns. `days_per_turn` says for each satellite how far the Earth turns under its plane for each
    degree that it moves, which is how locked shells are held together.

    The positions are those of the two-body propagator, and the elevation is calculated here from the vertical
    of the place, so no formula is shared with the exact check."""
    random = np.random.default_rng(seed)
    latitude_deg = random.uniform(*region.latitude_range_deg, NUM_PLACES)
    latitude_deg[0::4], latitude_deg[1::4] = region.latitude_range_deg
    longitude_deg = random.uniform(*region.longitude_range_deg, NUM_PLACES)
    places_m = geodetic_to_ecef(latitude_deg, longitude_deg)
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    earth_turned = np.sort(random.uniform(0, 2 * np.pi * turns * days_per_turn[0], NUM_MOMENTS))
    groups = {}
    for orbit, rate in zip(orbits, days_per_turn, strict=True):
        groups.setdefault((orbit.radius_m, rate), []).append(orbit)
    num_uncovered = 0
    for first in range(0, NUM_MOMENTS, MOMENTS_AT_ONCE):
        highest = np.full((len(earth_turned[first : first + MOMENTS_AT_ONCE]), NUM_PLACES), -1.0)
        for (radius_m, rate), members in groups.items():
            turning_rad_s = rate * mean_motion_rad_s(radius_m)
            moments_s = earth_turned[first : first + MOMENTS_AT_ONCE] / turning_rad_s
            satellites_m = KeplerCpu(members, UniformRotation(0.0, turning_rad_s)).positions_ecef(moments_s)
            sight_m = satellites_m[:, :, None] - places_m  # [time, satellite, place, xyz]
            sine = (sight_m * up).sum(axis=-1) / np.linalg.norm(sight_m, axis=-1)
            highest = np.maximum(highest, sine.max(axis=1))
        num_uncovered += int((highest < np.sin(np.radians(region.min_elevation_deg))).sum())
    return num_uncovered
