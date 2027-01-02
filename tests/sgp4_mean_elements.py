"""`sgp4_mean_elements` computed a second time, with NumPy and pyerfa: the twin of the C++ function.

It lives here and not in walkersim/reference because pyerfa is installed for the tests only.
"""

from collections.abc import Sequence

import erfa
import numpy as np
from walkersim._core import CircularOrbit, UtcEpoch

from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2


def teme_to_ecef(epoch: UtcEpoch, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return the matrices `[time, 3, 3]` that turn TEME into Earth-fixed positions.

    One turn about z by the Greenwich mean sidereal time of 1982, with UT1 = UTC and no polar motion.
    """
    universal_time = epoch.day_fraction + np.asarray(seconds_since_epoch) / 86400
    return erfa.rz(erfa.gmst82(epoch.julian_day, universal_time), np.eye(3))


def mean_elements(
    orbits: Sequence[CircularOrbit], epoch: UtcEpoch, inertial_to_ecef: np.ndarray
) -> np.ndarray:
    """Return `[orbit, element]` in the order of the fields of `Sgp4MeanElements`.

    `inertial_to_ecef` is the matrix `[3, 3]` at the epoch, from the axes in which the orbits are given. The
    satellite's position and velocity direction are turned from those axes to TEME, and the angles are read
    off them. Eccentricity 0, perigee at the satellite, mean motion from Kepler's third law.
    """
    rotation = teme_to_ecef(epoch, np.zeros(1))[0].T @ inertial_to_ecef
    elements = []
    for orbit in orbits:
        # The orbit's own axes: x to the node, z along the orbit normal.
        to_inertial = rotation_z(orbit.ascending_node_rad) @ rotation_x(orbit.inclination_rad)
        angle = orbit.argument_of_latitude_rad
        position = rotation @ to_inertial @ [np.cos(angle), np.sin(angle), 0]
        velocity = rotation @ to_inertial @ [-np.sin(angle), np.cos(angle), 0]

        normal = np.cross(position, velocity)
        node = np.cross([0, 0, 1], normal)
        node /= np.linalg.norm(node)
        elements.append(
            [
                np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / orbit.radius_m**3),
                0,
                np.arccos(normal[2]),
                np.arctan2(node[1], node[0]),
                np.arctan2(-node @ velocity, node @ position),
                0,
            ]
        )
    return np.array(elements)


def rotation_x(angle_rad: float) -> np.ndarray:
    """Return the matrix that turns a vector about x by the angle."""
    c, s = np.cos(angle_rad), np.sin(angle_rad)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rotation_z(angle_rad: float) -> np.ndarray:
    """Return the matrix that turns a vector about z by the angle."""
    c, s = np.cos(angle_rad), np.sin(angle_rad)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
