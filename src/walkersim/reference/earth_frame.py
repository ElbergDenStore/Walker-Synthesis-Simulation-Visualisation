"""From inertial to Earth-fixed coordinates: the readable twin of propagation/earth_frame.cpp.

Only the uniform rotation is here. The model `iau_2006` is a set of long published series; its second opinion
uses pyerfa, which is installed for the tests only, and is in tests/iau_2006_rotation.py.
"""

import numpy as np

from walkersim._core import UtcEpoch
from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY, EARTH_TURNS_AT_J2000, J2000_JULIAN_DATE


def earth_rotation_angle_rad(date: UtcEpoch) -> float:
    """Return the angle from the inertial x axis of `equator_of_date` to the Greenwich meridian.

    2 pi (0.7790572732640 + 1.00273781191135448 D), with D the days since J2000.0 (IERS Conventions 2010,
    chapter 5), without the whole turns. UT1 is taken equal to UTC. A whole day is one whole turn and a small
    part of another, so only that part is multiplied by all the days, and no digits are lost.
    """
    days_since_J2000 = (date.julian_day - J2000_JULIAN_DATE) + date.day_fraction
    part_of_day = np.mod(date.julian_day - J2000_JULIAN_DATE, 1) + date.day_fraction
    turns = EARTH_TURNS_AT_J2000 + part_of_day + EARTH_EXTRA_TURNS_PER_DAY * days_since_J2000
    return 2 * np.pi * np.mod(turns, 1)


def uniform_rotation(
    angle_at_epoch_rad: float, rate_rad_s: float, seconds_since_epoch: np.ndarray
) -> np.ndarray:
    """Return the matrices `[time, 3, 3]` that turn inertial into Earth-fixed positions.

    The Earth turns about the inertial z axis at a constant rate. The angle counts from the inertial x axis to
    the Greenwich meridian.
    """
    angle = angle_at_epoch_rad + rate_rad_s * np.asarray(seconds_since_epoch)
    cosine, sine = np.cos(angle), np.sin(angle)
    zero, one = np.zeros_like(angle), np.ones_like(angle)
    rows = [
        [cosine, sine, zero],
        [-sine, cosine, zero],
        [zero, zero, one],
    ]
    # The array of rows is [3, 3, time]; put the time first.
    return np.moveaxis(np.array(rows), -1, 0)
