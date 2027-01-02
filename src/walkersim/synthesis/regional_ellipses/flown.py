"""A design flown with SGP4 and left alone: does it serve at first, and for how long?

SGP4 (`walkersim.propagation`) is Vallado's code and shares nothing with the search. For orbits longer than
225 minutes it has the steady and the periodic pull of the Sun and the Moon, and the resonance of orbits of 12
and 24 hours with the shape of the Earth's gravity field, besides the flattening. For shorter ones it has the
flattening and J3 and J4. No air drag is assumed, and no engine ever corrects an orbit.

The satellites begin in the places of the design on `EPOCH`. Where a plane stands against the Sun and the Moon
depends on that date, and with it how fast a high orbit drifts, so another date gives other times.
"""

import math
from datetime import UTC, datetime
from functools import cache
from typing import NamedTuple

import numpy as np

from walkersim import _core
from walkersim._core import CircularOrbit, Sgp4Cpu, Sgp4MeanElements
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.orbit_drift import SECONDS_PER_DAY
from walkersim.geometry.repeating_ellipse import mean_motion_rad_s
from walkersim.propagation import earth_frame_at, utc_epoch
from walkersim.reference.visibility import look_angles

EPOCH = datetime(2027, 1, 1, tzinfo=UTC)
NUM_PLACES, NUM_MOMENTS = 60, 1500
LAST_DAY = 365
DAYS_BETWEEN_LOOKS = 5


class LeftAlone(NamedTuple):
    """What became of a design without any correction. Elevations are the lowest that were seen of the highest
    satellite, over random places and moments of one repetition of the track."""

    at_first_deg: float
    after_month_deg: float
    after_year_deg: float
    lowest_height_km: float
    """The lowest height above the equatorial radius that a satellite had in these looks. The Sun and the Moon
    move the perigee up and down, and below some 200 km a satellite is lost."""
    lost_day: int | None
    """The first look at which SGP4 says that a satellite has hit the ground. The elevations of later looks
    are then -90. None if all flew for the whole year."""
    first_gap_day: int | None
    """The first look, every `DAYS_BETWEEN_LOOKS` days, at which a place had no satellite above the minimum
    elevation. None if there was none in a year."""


def fly_alone(constellation: EllipseConstellation, region: Region) -> LeftAlone:
    """Fly a constellation for a year and look at it again and again."""
    propagator = sgp4_of(constellation)
    looks = {
        day: look(propagator, constellation.ellipse.repeat_s, region, day)
        for day in range(0, LAST_DAY + 1, DAYS_BETWEEN_LOOKS)
    }
    lost = [day for day, seen in looks.items() if seen.height_km == 0]
    gaps = [day for day, seen in looks.items() if seen.elevation_deg < region.min_elevation_deg]
    return LeftAlone(
        looks[0].elevation_deg,
        looks[30].elevation_deg,
        looks[LAST_DAY].elevation_deg,
        min(seen.height_km for seen in looks.values()),
        min(lost, default=None),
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


class Look(NamedTuple):
    """The lowest of what was seen during one repetition of the track."""

    elevation_deg: float
    """Of the highest satellite, over places and moments."""
    height_km: float
    """Of any satellite above the equatorial radius."""


LOST = Look(elevation_deg=-90.0, height_km=0.0)
"""If a satellite has hit the ground."""


def look(propagator: Sgp4Cpu, repeat_s: float, region: Region, day: int) -> Look:
    """Look at random places and moments during the repetition of the track that begins on this day. Half of
    the places lie on the edges of the region."""
    random = np.random.default_rng(day)
    latitude_deg = random.uniform(*region.latitude_range_deg, NUM_PLACES)
    longitude_deg = random.uniform(*region.longitude_range_deg, NUM_PLACES)
    latitude_deg[0::4], latitude_deg[1::4] = region.latitude_range_deg
    longitude_deg[0::8], longitude_deg[1::8] = region.longitude_range_deg
    longitude_deg[4::8], longitude_deg[5::8] = region.longitude_range_deg[::-1]
    moments_s = np.sort(random.uniform(0, repeat_s, NUM_MOMENTS)) + day * SECONDS_PER_DAY
    try:
        positions_m = propagator.positions_ecef(moments_s)
    except RuntimeError as error:
        if "decayed" not in str(error):
            raise
        return LOST
    elevation_deg, _, _ = look_angles(positions_m, latitude_deg, (longitude_deg + 180) % 360 - 180)
    lowest_m = np.linalg.norm(positions_m, axis=-1).min() - EARTH_RADIUS_EQUATOR_m
    return Look(float(elevation_deg.max(axis=-1).min()), float(lowest_m) / 1e3)


@cache
def _greenwich_rad() -> float:
    """Return the angle from SGP4's own axes to the meridian of Greenwich on `EPOCH`: where a circular orbit
    gets its node in those axes if it crosses the equator above Greenwich."""
    frame = earth_frame_at(EPOCH, "equator_of_date")
    above_greenwich = CircularOrbit(
        2 * EARTH_RADIUS_EQUATOR_m, math.radians(60), frame.angle_at_epoch_rad, 0.0
    )
    return _core.sgp4_mean_elements([above_greenwich], utc_epoch(EPOCH), frame)[0].ascending_node_rad
