"""The axes of a satellite and the direction in which it sees a user: the twin of physics/satellite_frame.cpp.

Vectors are Earth-fixed, `[..., xyz]`.
"""

import numpy as np

from walkersim.constants import EARTH_ROTATION_RATE_rad_s


def satellite_axes(
    position_m: np.ndarray, velocity_m_s: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the unit vectors along the flight, across it, and down to the Earth's centre.

    `velocity_m_s` is the rate of change of the Earth-fixed position. The attitude follows the orbit, not the
    track on the turning Earth, so the speed of the Earth's rotation is added to it.
    """
    earth_rotation_rad_s = np.array([0, 0, EARTH_ROTATION_RATE_rad_s])
    inertial_velocity_m_s = velocity_m_s + np.cross(earth_rotation_rad_s, position_m)
    down = _unit(-position_m)
    across = _unit(np.cross(down, inertial_velocity_m_s))
    return np.cross(across, down), across, down


def direction_to_user(
    position_m: np.ndarray, velocity_m_s: np.ndarray, user_m: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return the direction cosines u (along the flight) and v (across it) of the user, `[...]`."""
    along, across, _ = satellite_axes(position_m, velocity_m_s)
    towards_user = _unit(user_m - position_m)
    return np.sum(towards_user * along, axis=-1), np.sum(towards_user * across, axis=-1)


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / np.linalg.norm(vector, axis=-1, keepdims=True)
