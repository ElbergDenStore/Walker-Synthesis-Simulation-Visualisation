"""A design left alone for a year: does it serve at first, for how long, and does a satellite come down?

Two ways to fly it, looked at in the same way:

- SGP4 (`walkersim.propagation`) is Vallado's code and shares nothing with the search. For orbits longer than
  225 minutes it has the steady and the periodic pull of the Sun and the Moon, for shorter ones only the
  flattening, J3 and J4. The resonance with the uneven gravity of the Earth is in it for one turn a day, and
  for two turns a day from an eccentricity of 0.5 on (`sgp4_has_the_resonance`). For other orbits it says
  nothing about it.
- `integrated.py` adds up the forces itself and has the resonance for all orbits.

No air drag is assumed, and no engine ever corrects an orbit. But a satellite that dips below
`LOWEST_SAFE_HEIGHT_km` is lost, whatever the calculation goes on to say.

The satellites begin in the places of the design on `EPOCH`. Where a plane stands against the Sun and the Moon
depends on that date, and with it how fast a high orbit drifts, so another date gives other times.
"""

import math
from datetime import UTC, datetime
from functools import cache
from typing import NamedTuple, Protocol

import numpy as np

from walkersim import _core
from walkersim._core import CircularOrbit, Sgp4Cpu, Sgp4MeanElements
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY
from walkersim.geometry.repeating_ellipse import RepeatingEllipse, mean_motion_rad_s
from walkersim.propagation import earth_frame_at, utc_epoch
from walkersim.reference.visibility import look_angles

EPOCH = datetime(2027, 1, 1, tzinfo=UTC)
NUM_PLACES, NUM_MOMENTS = 60, 1500
LAST_DAY = 365
DAYS_BETWEEN_LOOKS = 5
LOWEST_SAFE_HEIGHT_km = 120.0
"""Above the equatorial radius. No satellite gets around the Earth below it, because of the air."""
SECONDS_BETWEEN_HEIGHTS = 30.0
"""Within half of it, a satellite near its perigee changes its height by less than a kilometre."""


class Flying(Protocol):
    """Whatever says where satellites are: SGP4, or an integrated flight."""

    def positions_ecef(self, seconds_since_epoch: np.ndarray) -> np.ndarray:
        """Return Earth-fixed positions in metres, `[time, satellite, xyz]`."""
        ...


class YearAlone(NamedTuple):
    """What became of a design without any correction. Elevations are the lowest that were seen of the highest
    satellite, over random places and moments of one repetition of the track."""

    at_first_deg: float
    after_month_deg: float
    after_year_deg: float
    lowest_height_km: float
    """The lowest height above the equatorial radius that a satellite had in these looks, until one was lost.
    The Sun and the Moon move the perigee up and down."""
    lost_day: int | None
    """The first look in which a satellite is below `LOWEST_SAFE_HEIGHT_km`. The elevations of this and all
    later looks are then -90. None if all flew for the whole year."""
    first_gap_day: int | None
    """The first look, every `DAYS_BETWEEN_LOOKS` days, at which a place had no satellite above the minimum
    elevation. None if there was none in a year."""


class Look(NamedTuple):
    """The lowest of what was seen during one repetition of the track."""

    elevation_deg: float
    """Of the highest satellite, over places and moments."""
    height_km: float
    """Of any satellite above the equatorial radius."""


def fly_with_sgp4(constellation: EllipseConstellation, region: Region) -> YearAlone:
    """Fly a constellation for a year with SGP4 and look at it again and again."""
    looks = looks_of_a_year(sgp4_of(constellation), constellation, region)
    return sum_up(looks, region.min_elevation_deg)


def sgp4_has_the_resonance(ellipse: RepeatingEllipse) -> bool:
    """Say whether SGP4 has the resonance of this orbit with the uneven gravity of the Earth (`irez` in
    SGP4.cpp)."""
    turns_per_day = ellipse.track.turns / ellipse.track.days
    return turns_per_day == 1 or (turns_per_day == 2 and ellipse.eccentricity >= 0.5)


def looks_of_a_year(
    propagator: Flying, constellation: EllipseConstellation, region: Region
) -> dict[int, Look]:
    """Look at a constellation every `DAYS_BETWEEN_LOOKS` days, by day. The looks end when a satellite is
    lost."""
    looks = {}
    for day in range(0, LAST_DAY + 1, DAYS_BETWEEN_LOOKS):
        looks[day] = look_on_day(propagator, constellation, region, day)
        if looks[day].height_km < LOWEST_SAFE_HEIGHT_km:
            break
    return looks


def sum_up(looks: dict[int, Look], min_elevation_deg: float) -> YearAlone:
    """Say what became of a constellation that was seen so."""
    last_day, last = max(looks.items())
    is_lost = last.height_km < LOWEST_SAFE_HEIGHT_km

    def elevation_deg(day: int) -> float:
        return -90.0 if is_lost and day >= last_day else looks[day].elevation_deg

    gaps = [day for day in looks if elevation_deg(day) < min_elevation_deg]
    return YearAlone(
        elevation_deg(0),
        elevation_deg(30),
        elevation_deg(LAST_DAY),
        min(seen.height_km for seen in looks.values()),
        last_day if is_lost else None,
        min(gaps, default=None),
    )


def sgp4_of(constellation: EllipseConstellation) -> Sgp4Cpu:
    """Return a propagator whose satellites start on `EPOCH` where the design has them at phase 0."""
    ellipse = constellation.ellipse
    return Sgp4Cpu(
        [
            Sgp4MeanElements(
                float(mean_motion_rad_s(ellipse.semi_major_axis_m)),
                ellipse.eccentricity,
                math.radians(ellipse.inclination_deg),
                math.radians(node_deg) + _greenwich_rad(),
                math.radians(ellipse.argument_of_perigee_deg),
                math.radians(anomaly_deg),
            )
            for node_deg, anomaly_deg in zip(
                constellation.nodes_deg, constellation.mean_anomalies_deg, strict=True
            )
        ],
        utc_epoch(EPOCH),
    )


def look_on_day(propagator: Flying, constellation: EllipseConstellation, region: Region, day: int) -> Look:
    """Look at random places and moments during the repetition of the track that begins on this day, and at
    the heights during its first turn. Half of the places lie on the edges of the region."""
    random = np.random.default_rng(day)
    latitude_deg = random.uniform(*region.latitude_range_deg, NUM_PLACES)
    longitude_deg = random.uniform(*region.longitude_range_deg, NUM_PLACES)
    latitude_deg[0::4], latitude_deg[1::4] = region.latitude_range_deg
    longitude_deg[0::8], longitude_deg[1::8] = region.longitude_range_deg
    longitude_deg[4::8], longitude_deg[5::8] = region.longitude_range_deg[::-1]
    repeat_s, begins_s = constellation.ellipse.repeat_s, day * SECONDS_PER_DAY
    moments_s = np.sort(random.uniform(0, repeat_s, NUM_MOMENTS)) + begins_s
    one_turn_s = np.arange(0, repeat_s / constellation.ellipse.track.turns, SECONDS_BETWEEN_HEIGHTS)
    try:
        positions_m = propagator.positions_ecef(moments_s)
        distance_m = np.linalg.norm(propagator.positions_ecef(one_turn_s + begins_s), axis=-1)
    except RuntimeError as error:  # SGP4 itself gives up on a satellite below the ground
        if "decayed" not in str(error):
            raise
        return Look(elevation_deg=-90.0, height_km=0.0)
    elevation_deg, _, _ = look_angles(positions_m, latitude_deg, (longitude_deg + 180) % 360 - 180)
    return Look(
        float(elevation_deg.max(axis=-1).min()), float(distance_m.min() - EARTH_RADIUS_EQUATOR_m) / 1e3
    )


@cache
def _greenwich_rad() -> float:
    """Return the angle from SGP4's own axes to the meridian of Greenwich on `EPOCH`: where a circular orbit
    gets its node in those axes if it crosses the equator above Greenwich."""
    frame = earth_frame_at(EPOCH, "equator_of_date")
    above_greenwich = CircularOrbit(
        2 * EARTH_RADIUS_EQUATOR_m, math.radians(60), frame.angle_at_epoch_rad, 0.0
    )
    return _core.sgp4_mean_elements([above_greenwich], utc_epoch(EPOCH), frame)[0].ascending_node_rad
