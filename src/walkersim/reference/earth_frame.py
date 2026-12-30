"""From inertial to Earth-fixed coordinates: the readable twin of propagation/earth_frame.cpp.

Only the model `sidereal_rotation` is here. The model `iau_2006` is a set of long published series;
its second opinion uses pyerfa, which is installed for the tests only, and is in tests/iau_2006_rotation.py.
"""

import numpy as np

from walkersim._core import UtcEpoch
from walkersim.constants import (
    J2000_JULIAN_DATE,
    EARTH_ROTATION_RATE_rad_s,
    GMST_AT_J2000_deg,
    GMST_RATE_deg_per_day,
)


def inertial_to_ecef_sidereal_rotation(epoch: UtcEpoch, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return the matrices `[time, 3, 3]` from inertial to Earth-fixed positions, model `sidereal_rotation`.

    The Earth turns about the inertial z axis: by the Greenwich mean sidereal time at the epoch (linear part
    of the IAU 1982 formula), then at a constant rate. This is what MATLAB's `fast_walker_ecef` does.
    """
    days_since_J2000 = (epoch.julian_day - J2000_JULIAN_DATE) + epoch.day_fraction
    sidereal_time_deg = np.mod(GMST_AT_J2000_deg + GMST_RATE_deg_per_day * days_since_J2000, 360)
    angle = np.deg2rad(sidereal_time_deg) + EARTH_ROTATION_RATE_rad_s * np.asarray(seconds_since_epoch)

    cosine, sine = np.cos(angle), np.sin(angle)
    zero, one = np.zeros_like(angle), np.ones_like(angle)
    rows = [
        [cosine, sine, zero],
        [-sine, cosine, zero],
        [zero, zero, one],
    ]
    # The array of rows is [3, 3, time]; put the time first.
    return np.moveaxis(np.array(rows), -1, 0)
