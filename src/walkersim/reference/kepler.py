"""Two-body motion on circular orbits: the readable twin of propagation/kepler_cpu.cpp.

The Earth is a point mass, so each satellite moves along its circle at a constant angular speed, given by
Kepler's third law. This is what MATLAB's `fast_walker_ecef` does.
"""

from collections.abc import Sequence

import numpy as np

from walkersim.constants import EARTH_GRAVITATIONAL_PARAMETER_m3_s2
from walkersim.reference.walker_elements import CircularOrbit


def positions_inertial(orbits: Sequence[CircularOrbit], seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return inertial positions in metres, `[time, satellite, xyz]`."""
    positions = [_positions_of_one_satellite(orbit, np.asarray(seconds_since_epoch)) for orbit in orbits]
    return np.stack(positions, axis=1)


def _positions_of_one_satellite(orbit: CircularOrbit, seconds_since_epoch: np.ndarray) -> np.ndarray:
    """Return `[time, xyz]`: move along the circle, tilt it by the inclination, turn it to its node."""
    # Kepler's third law
    mean_motion_rad_s = np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / orbit.radius_m**3)
    angle_from_node = orbit.argument_of_latitude_rad + mean_motion_rad_s * seconds_since_epoch

    # In the orbit's plane, with the first axis towards the ascending node.
    along_node = orbit.radius_m * np.cos(angle_from_node)
    across_node = orbit.radius_m * np.sin(angle_from_node)

    cos_node, sin_node = np.cos(orbit.ascending_node_rad), np.sin(orbit.ascending_node_rad)
    cos_inclination, sin_inclination = np.cos(orbit.inclination_rad), np.sin(orbit.inclination_rad)
    x = along_node * cos_node - across_node * cos_inclination * sin_node
    y = along_node * sin_node + across_node * cos_inclination * cos_node
    z = across_node * sin_inclination
    return np.stack([x, y, z], axis=-1)


def positions_ecef(
    orbits: Sequence[CircularOrbit], seconds_since_epoch: np.ndarray, inertial_to_ecef: np.ndarray
) -> np.ndarray:
    """Return Earth-fixed positions in metres, `[time, satellite, xyz]`.

    `inertial_to_ecef` holds one rotation matrix per time, `[time, 3, 3]`, from `reference.earth_frame`.
    """
    inertial = positions_inertial(orbits, seconds_since_epoch)
    # For every time t and satellite s: the matrix of that time (rows i, columns j) times the position (j).
    return np.einsum("tij,tsj->tsi", inertial_to_ecef, inertial)
