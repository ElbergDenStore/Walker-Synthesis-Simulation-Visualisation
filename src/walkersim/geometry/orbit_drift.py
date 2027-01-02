"""How the turning, flattened Earth moves an orbit and its ground track, and where a geostationary satellite
stands.

**The flattening, J2.** The Earth is wider at the equator than a sphere would be. The pull of that extra ring
turns every orbit slowly, in two ways: the whole orbital plane about the Earth's axis, and an ellipse within
its own plane. Both angles grow steadily; the formulas are the steady ("secular") rates of first order in J2
(Vallado, Fundamentals of Astrodynamics and Applications, section 9.6; SMAD, section 6.2). The next terms of
the Earth's field, J3 and J4, are about 400 to 700 times smaller than J2 and are left out of these rates, as
are air drag, the Moon and the Sun.

**North and south, J3.** What J3 does to a circular orbit is small but adds up over weeks: the orbit stays
nearly a circle, whose centre moves away from the Earth's (`frozen_shift_m`).

`n` is the mean motion sqrt(mu / a^3), `p` the semi-latus rectum a (1 - e^2), `i` the inclination.
"""

import math

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_ROTATION_RATE_rad_s,
)
from walkersim.geodesy import geodetic_to_ecef

EARTH_J2 = 1.08262668e-3
"""Strength of the Earth's flattening in its gravity field, without a unit (EGM96)."""

EARTH_J3 = -2.53265649e-6
"""Strength of the difference between the Earth's north and south in its gravity field (EGM96)."""

SECONDS_PER_DAY = 86400.0

CRITICAL_INCLINATION_deg = math.degrees(math.acos(math.sqrt(1 / 5)))
"""The inclination, 63.43 degrees, at which an ellipse does not turn within its plane: 5 cos^2(i) = 1. The
other one is 180 degrees minus it."""


def node_drift_deg_per_day(
    semi_major_axis_m: ArrayLike, eccentricity: ArrayLike, inclination_deg: ArrayLike
) -> np.ndarray:
    """Return how fast the orbital plane turns about the Earth's axis: -(3/2) J2 n (Re/p)^2 cos(i).

    Positive is eastward. The plane of a prograde orbit (below 90 degrees) turns westward.
    """
    cos_inclination = np.cos(np.radians(inclination_deg))
    return -1.5 * _flattening_rate_deg_per_day(semi_major_axis_m, eccentricity) * cos_inclination


def apogee_drift_deg_per_day(
    semi_major_axis_m: ArrayLike, eccentricity: ArrayLike, inclination_deg: ArrayLike
) -> np.ndarray:
    """Return how fast an ellipse turns within its plane: (3/4) J2 n (Re/p)^2 (5 cos^2(i) - 1).

    Positive is in the direction of flight. The highest point (apogee) and the lowest (perigee) turn together.
    """
    cos_inclination = np.cos(np.radians(inclination_deg))
    rate = _flattening_rate_deg_per_day(semi_major_axis_m, eccentricity)
    return 0.75 * rate * (5 * cos_inclination**2 - 1)


def frozen_shift_m(inclination_deg: ArrayLike) -> np.ndarray:
    """Return how far the centre of a frozen orbit lies from the Earth's centre: |J3| / (2 J2) Re sin(i).

    An orbit with a small eccentricity e is a circle whose centre is moved by a e away from the perigee. J3
    pushes that centre, and J2 turns the push around as it turns an ellipse (`apogee_drift_deg_per_day`).
    Where the two balance, the orbit stays as it is, a *frozen orbit*. Its centre is moved towards the
    southernmost place of the orbit, so the satellite is this much lower in the far north and as much higher
    in the far south. The height of the orbit cancels out.

    Good to about 2 km up to 55 degrees of inclination and from 72 degrees. In between, around the critical
    inclination, J2 hardly turns the ellipse and the terms left out here, J5 and J7, outweigh J3.
    """
    balance_m = -EARTH_J3 / (2 * EARTH_J2) * EARTH_RADIUS_EQUATOR_m
    return balance_m * np.sin(np.radians(inclination_deg))


def shift_south_m(orbit_height_m: float, inclination_deg: float, days: ArrayLike) -> np.ndarray:
    """Return how far the centre of an orbit has moved south, in the orbital plane, that began as a circle and
    is left alone.

    The centre goes around the one of the frozen orbit at the rate of `apogee_drift_deg_per_day`. So it moves
    out to twice `frozen_shift_m`, and back to where it began.
    """
    rate_deg_per_day = apogee_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + orbit_height_m, 0, inclination_deg)
    turned_rad = np.radians(rate_deg_per_day * np.asarray(days))
    return frozen_shift_m(inclination_deg) * (1 - np.cos(turned_rad))


def _flattening_rate_deg_per_day(semi_major_axis_m: ArrayLike, eccentricity: ArrayLike) -> np.ndarray:
    """Return J2 n (Re/p)^2, which both drifts are multiples of."""
    semi_latus_rectum_m = np.asarray(semi_major_axis_m) * (1 - np.asarray(eccentricity) ** 2)
    mean_motion_deg_per_day = np.degrees(_mean_motion_rad_s(semi_major_axis_m)) * SECONDS_PER_DAY
    return EARTH_J2 * mean_motion_deg_per_day * (EARTH_RADIUS_EQUATOR_m / semi_latus_rectum_m) ** 2


def _mean_motion_rad_s(semi_major_axis_m: ArrayLike) -> np.ndarray:
    return np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / np.asarray(semi_major_axis_m) ** 3)


def turns_per_day_under_plane(orbit_height_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return how often a satellite on a circular orbit goes around while the Earth turns once under it.

    A whole number means that the ground track closes after one such day and repeats. A turn is counted from
    one northward crossing of the equator to the next. The flattened Earth moves that crossing within the
    plane at the rate at which it turns an ellipse, so the satellite gains n + (3/4) J2 n (Re/p)^2 (5 cos^2(i)
    - 1) on it. The small change of n itself is left out, as in the propagator (`sgp4_propagator`): at most
    0.14 % at 400 km, above the equator, and below 0.1 % from 27 degrees of inclination upwards.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + np.asarray(orbit_height_m)
    mean_motion_deg_per_day = np.degrees(_mean_motion_rad_s(orbit_radius_m)) * SECONDS_PER_DAY
    satellite_deg_per_day = mean_motion_deg_per_day + apogee_drift_deg_per_day(
        orbit_radius_m, 0, inclination_deg
    )
    return satellite_deg_per_day / _earth_under_plane_deg_per_day(orbit_radius_m, inclination_deg)


def day_under_plane_s(orbit_height_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return how long the Earth takes to turn once under the plane of a circular orbit.

    It is a little less than a day for a prograde orbit, because its plane comes to meet the Earth.
    """
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + np.asarray(orbit_height_m)
    return 360 / _earth_under_plane_deg_per_day(orbit_radius_m, inclination_deg) * SECONDS_PER_DAY


def track_shift_deg_per_turn(orbit_height_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return by how many degrees of longitude the ground track moves west with each turn of the satellite."""
    return 360 / turns_per_day_under_plane(orbit_height_m, inclination_deg)


def _earth_under_plane_deg_per_day(semi_major_axis_m: ArrayLike, inclination_deg: ArrayLike) -> np.ndarray:
    """Return how fast the Earth turns, seen from the plane of a circular orbit."""
    earth_deg_per_day = math.degrees(EARTH_ROTATION_RATE_rad_s) * SECONDS_PER_DAY
    return earth_deg_per_day - node_drift_deg_per_day(semi_major_axis_m, 0, inclination_deg)


def synchronous_semi_major_axis_m(turns_per_earth_rotation: float = 1) -> float:
    """Return the semi-major axis at which a satellite goes around this often while the Earth turns once.

    Kepler's third law: a = (mu / n^2)^(1/3). 1 is the geostationary orbit, 2 that of the Molniya satellites.
    """
    mean_motion_rad_s = turns_per_earth_rotation * EARTH_ROTATION_RATE_rad_s
    return (EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / mean_motion_rad_s**2) ** (1 / 3)


def geostationary_elevation_deg(latitude_deg: ArrayLike) -> np.ndarray:
    """Return how high a geostationary satellite stands, seen from its own longitude. Negative is below the
    horizon.

    The angle between the horizon of a place on the WGS84 ellipsoid and the line to the satellite, which is
    above the equator. This is the highest it can stand at that latitude: from other longitudes it is lower.
    """
    latitude_rad = np.radians(latitude_deg)
    up = np.stack([np.cos(latitude_rad), np.zeros_like(latitude_rad), np.sin(latitude_rad)], axis=-1)
    satellite_m = np.array([synchronous_semi_major_axis_m(), 0, 0])
    to_satellite_m = satellite_m - geodetic_to_ecef(latitude_deg, np.zeros_like(latitude_rad))
    sin_elevation = (to_satellite_m * up).sum(axis=-1) / np.linalg.norm(to_satellite_m, axis=-1)
    return np.degrees(np.arcsin(sin_elevation))
