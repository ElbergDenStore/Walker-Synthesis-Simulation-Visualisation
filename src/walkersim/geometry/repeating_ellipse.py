"""Elliptical orbits whose ground track repeats, and where their satellites are over the turning Earth.

**Lingering.** A satellite on an ellipse is slow near its highest point, the apogee, and spends most of its
time there. If the track repeats, the apogee returns over the same places.

**The track.** R turns of the satellite take as long as D turns of the Earth under the orbital plane. The
flattened Earth turns that plane by W' (`node_drift_deg_per_day`), so the mean motion n has to be

    n = (R / D) (w_earth - W'),        and Kepler's third law gives  a = (mu / n^2)^(1/3).

W' depends on a, which makes this an equation for a; it is solved by repetition. n counts turns from perigee
to perigee. That is also the time from one crossing of the equator to the next if the apogee stays where it is
in the plane. It does by itself at 63.43 and 116.57 degrees of inclination. Elsewhere it turns at the rate of
`apogee_drift_deg_per_day`, and here it is taken to be held against that by the satellite's engine. A circle
has no apogee to hold; its turns are counted from the equator, which the flattening moves at the same rate
(the rule of `turns_per_day_under_plane`).

**The place.** With the eccentric anomaly E from Kepler's equation M = E - e sin E, the satellite is at

    x = a (cos E - e),    y = a sqrt(1 - e^2) sin E,    distance a (1 - e cos E)

in its plane, x towards the perigee. The plane is then turned by the argument of perigee, the inclination and
the longitude of the node over the Earth (Vallado, Fundamentals of Astrodynamics and Applications, sections
2.2 and 2.6). While the mean anomaly M grows by an angle, that longitude falls by D / R times it.

All functions take numbers or arrays that fit together.
"""

import math
from typing import NamedTuple

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_ROTATION_RATE_rad_s,
)
from walkersim.geometry.orbit_drift import (
    SECONDS_PER_DAY,
    CRITICAL_INCLINATION_deg,
    apogee_drift_deg_per_day,
    node_drift_deg_per_day,
)
from walkersim.geometry.repeating_track import RepeatingTrack

CRITICAL_INCLINATIONS_deg = (CRITICAL_INCLINATION_deg, 180 - CRITICAL_INCLINATION_deg)
"""Where the apogee stays over its latitude: eastward and westward orbits."""

RAD_PER_S_IN_DEG_PER_DAY = math.radians(1) / SECONDS_PER_DAY
"""Turns degrees a day into radians a second."""

MOST_KEPLER_STEPS = 8
"""Three or four are enough for the orbits here. Without an answer after so many, it is an error."""
NUM_REPETITIONS = 8
"""Each repetition makes the error of the semi-major axis about a thousand times smaller."""


class RepeatingEllipse(NamedTuple):
    """One orbit whose track repeats. The argument of perigee is counted from the northward crossing of the
    equator: at 270 degrees the apogee is the northernmost point, at 90 the southernmost."""

    track: RepeatingTrack
    eccentricity: float
    inclination_deg: float
    argument_of_perigee_deg: float

    @property
    def semi_major_axis_m(self) -> float:
        """Half the long axis of the ellipse."""
        return float(repeating_semi_major_axis_m(self.track, self.eccentricity, self.inclination_deg))

    @property
    def apogee_height_m(self) -> float:
        """The greatest height above the equatorial radius."""
        return self.semi_major_axis_m * (1 + self.eccentricity) - EARTH_RADIUS_EQUATOR_m

    @property
    def perigee_height_m(self) -> float:
        """The lowest height above the equatorial radius."""
        return self.semi_major_axis_m * (1 - self.eccentricity) - EARTH_RADIUS_EQUATOR_m

    @property
    def repeat_s(self) -> float:
        """How long it takes until the track repeats."""
        return self.track.turns * 2 * math.pi / float(mean_motion_rad_s(self.semi_major_axis_m))

    @property
    def apogee_drift_deg_per_year(self) -> float:
        """How fast the apogee would turn within the plane if nothing held it; the flattening alone."""
        orbit = (self.semi_major_axis_m, self.eccentricity, self.inclination_deg)
        return float(apogee_drift_deg_per_day(*orbit)) * 365.25


def mean_motion_rad_s(semi_major_axis_m: ArrayLike) -> np.ndarray:
    """Return the mean angle per second, Kepler's third law."""
    return np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / np.asarray(semi_major_axis_m) ** 3)


def repeating_semi_major_axis_m(
    track: RepeatingTrack, eccentricity: ArrayLike, inclination_deg: ArrayLike
) -> np.ndarray:
    """Return the semi-major axis at which an orbit repeats the track, as said at the top of this file."""
    eccentricity = np.asarray(eccentricity, dtype=float)
    turns_per_day = track.turns / track.days
    mean_motion = np.full(np.broadcast(eccentricity, inclination_deg).shape, 1.0)
    mean_motion *= turns_per_day * EARTH_ROTATION_RATE_rad_s
    for _ in range(NUM_REPETITIONS):
        orbit = (_semi_major_axis_m(mean_motion), eccentricity, inclination_deg)
        earth_under_plane = (
            EARTH_ROTATION_RATE_rad_s - node_drift_deg_per_day(*orbit) * RAD_PER_S_IN_DEG_PER_DAY
        )
        equator_moves = np.where(
            eccentricity == 0, apogee_drift_deg_per_day(*orbit) * RAD_PER_S_IN_DEG_PER_DAY, 0.0
        )
        mean_motion = turns_per_day * earth_under_plane - equator_moves
    return _semi_major_axis_m(mean_motion)


def highest_eccentricity(track: RepeatingTrack, perigee_height_m: float) -> float:
    """Return the eccentricity at which the perigee is this high without the flattening of the Earth.

    The flattening changes the semi-major axis, and with it the height of the perigee, by up to 2 km with one
    turn a day, 4 km with two and 10 km with four, depending on the inclination."""
    semi_major_axis_m = _semi_major_axis_m(track.turns / track.days * EARTH_ROTATION_RATE_rad_s)
    return float(1 - (EARTH_RADIUS_EQUATOR_m + perigee_height_m) / semi_major_axis_m)


def eccentric_anomaly_rad(mean_anomaly_rad: ArrayLike, eccentricity: ArrayLike) -> np.ndarray:
    """Solve Kepler's equation M = E - e sin E for E.

    Newton's method with the second derivative (Halley), from Danby's first guess E = M + 0.85 e sign(sin M).
    Each step leaves an error of the order of the cube of the one before, so the last one may be 1e-5. For
    eccentricities up to 0.9 the residual is then below 1e-13.
    """
    mean_anomaly, eccentricity = np.asarray(mean_anomaly_rad, float), np.asarray(eccentricity, float)
    if not eccentricity.any():
        return mean_anomaly + np.zeros_like(eccentricity)
    shape = np.broadcast_shapes(mean_anomaly.shape, eccentricity.shape)
    if eccentricity.size > 1 and mean_anomaly.size * eccentricity.size == math.prod(shape):
        # Every anomaly is asked for with every eccentricity. Those that come several times are solved once.
        different, which = np.unique(eccentricity, return_inverse=True, axis=0)
        if len(different) < len(eccentricity):
            return eccentric_anomaly_rad(mean_anomaly, different)[which.ravel()]
    eccentric = mean_anomaly + 0.85 * eccentricity * np.sign(np.sin(mean_anomaly))
    for _ in range(MOST_KEPLER_STEPS):
        sine, cosine = eccentricity * np.sin(eccentric), eccentricity * np.cos(eccentric)
        error, slope = eccentric - sine - mean_anomaly, 1 - cosine
        step = error / (slope - error * sine / (2 * slope))
        eccentric = eccentric - step
        if np.abs(step).max(initial=0.0) < 1e-5:
            return eccentric
    raise ArithmeticError("Kepler's equation is not solved; the eccentricity must be below 0.9")


def positions_over_earth_m(
    semi_major_axis_m: ArrayLike,
    eccentricity: ArrayLike,
    inclination_rad: ArrayLike,
    argument_of_perigee_rad: ArrayLike,
    node_longitude_rad: ArrayLike,
    mean_anomaly_rad: ArrayLike,
) -> np.ndarray:
    """Return Earth-fixed positions `[..., xyz]` in metres. `node_longitude_rad` is the longitude over the
    Earth of the northward crossing of the equator, at the moment that is asked for."""
    eccentric = eccentric_anomaly_rad(mean_anomaly_rad, eccentricity)
    return _turned_over_earth(
        semi_major_axis_m * (np.cos(eccentric) - eccentricity),
        semi_major_axis_m * np.sqrt(1 - np.square(eccentricity)) * np.sin(eccentric),
        inclination_rad,
        argument_of_perigee_rad,
        node_longitude_rad,
    )


def velocities_over_earth_m(
    track: RepeatingTrack,
    semi_major_axis_m: ArrayLike,
    eccentricity: ArrayLike,
    inclination_rad: ArrayLike,
    argument_of_perigee_rad: ArrayLike,
    node_longitude_rad: ArrayLike,
    mean_anomaly_rad: ArrayLike,
) -> np.ndarray:
    """Return how fast these positions change over the Earth, `[..., xyz]` in metres per radian of mean
    anomaly.

    The derivative of the position in the plane, a (-sin E, sqrt(1 - e^2) cos E) / (1 - e cos E), turned like
    the position, plus what the node does: D / R radians westward for each radian."""
    eccentric = eccentric_anomaly_rad(mean_anomaly_rad, eccentricity)
    per_radian_m = semi_major_axis_m / (1 - eccentricity * np.cos(eccentric))
    angles = (inclination_rad, argument_of_perigee_rad, node_longitude_rad)
    along_ellipse = _turned_over_earth(
        -per_radian_m * np.sin(eccentric),
        per_radian_m * np.sqrt(1 - np.square(eccentricity)) * np.cos(eccentric),
        *angles,
    )
    position_m = positions_over_earth_m(semi_major_axis_m, eccentricity, *angles, mean_anomaly_rad)
    east_m = np.stack([-position_m[..., 1], position_m[..., 0], np.zeros_like(position_m[..., 0])], axis=-1)
    return along_ellipse - track.days_per_turn * east_m


def _turned_over_earth(
    to_perigee: np.ndarray,
    across: np.ndarray,
    inclination_rad: ArrayLike,
    argument_of_perigee_rad: ArrayLike,
    node_longitude_rad: ArrayLike,
) -> np.ndarray:
    """Return `[..., xyz]` in Earth-fixed axes of a vector in the orbital plane, given by its parts towards
    the perigee and a quarter turn ahead of it."""
    cos_perigee, sin_perigee = np.cos(argument_of_perigee_rad), np.sin(argument_of_perigee_rad)
    to_node = to_perigee * cos_perigee - across * sin_perigee
    quarter_turn_later = to_perigee * sin_perigee + across * cos_perigee
    level = quarter_turn_later * np.cos(inclination_rad)
    cos_node, sin_node = np.cos(node_longitude_rad), np.sin(node_longitude_rad)
    return np.stack(
        [
            to_node * cos_node - level * sin_node,
            to_node * sin_node + level * cos_node,
            quarter_turn_later * np.sin(inclination_rad),
        ],
        axis=-1,
    )


def _semi_major_axis_m(mean_motion_rad_s: ArrayLike) -> np.ndarray:
    return (EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / np.square(mean_motion_rad_s)) ** (1 / 3)
