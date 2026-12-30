"""The `iau_2006` Earth frame computed a second time, with pyerfa: the twin of `iau_2006_rotation` in C++.

It lives here and not in walkersim/reference because pyerfa is installed for the tests only.
"""

import erfa
import numpy as np
from walkersim._core import UtcEpoch

TERRESTRIAL_TIME_MINUS_UTC_s = 69.184


def inertial_to_ecef_iau_2006(epoch: UtcEpoch, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return the matrices `[time, 3, 3]` that turn inertial (GCRF) into Earth-fixed positions.

    IAU 2006/2000A with UT1 = UTC and no polar motion. The C++ kernel builds the direction of the Earth's axis
    from the precession angles and the nutation series. This uses the other form in the IERS Conventions
    (2010), section 5.5.4: one series for each of the two coordinates of that direction.
    """
    day = epoch.julian_day
    universal_time = epoch.day_fraction + np.asarray(seconds_since_epoch) / 86400
    terrestrial_time = universal_time + TERRESTRIAL_TIME_MINUS_UTC_s / 86400

    pole_x, pole_y = erfa.xy06(day, terrestrial_time)
    origin_locator = erfa.s06(day, terrestrial_time, pole_x, pole_y)
    celestial_to_intermediate = erfa.c2ixys(pole_x, pole_y, origin_locator)

    earth_rotation_angle = erfa.era00(day, universal_time)
    polar_motion = erfa.pom00(0, 0, erfa.sp00(day, terrestrial_time))
    return erfa.c2tcio(celestial_to_intermediate, earth_rotation_angle, polar_motion)
