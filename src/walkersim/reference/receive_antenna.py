"""How much of another satellite a user's antenna picks up: the twin of physics/receive_antenna.cpp.

Directions are unit vectors from the user, `[east, north, up]`. The antenna points at one satellite, and the
result is its power gain towards the other, relative to the gain towards the one it points at.
"""

import numpy as np
from scipy.special import j1

from walkersim.constants import STEERING_LOSS_COS_EXPONENT, ARRAY_ELEMENT_GAIN_dBi
from walkersim.reference.beam_gain import array_factor


def flat_array_relative_gain(gain_dBi: float, pointed_at: np.ndarray, other: np.ndarray) -> float:
    """Return the relative gain of a square array that lies on the ground and faces the zenith.

    It has the array factor and the element pattern of the satellites' arrays, and as many elements as its
    gain needs, but at least one.
    """
    num_elements = 10 ** ((gain_dBi - ARRAY_ELEMENT_GAIN_dBi) / 10)
    elements_per_side = max(round(np.sqrt(num_elements)), 1)
    offset_east, offset_north, _ = other - pointed_at
    field = array_factor(elements_per_side, offset_east) * array_factor(elements_per_side, offset_north)
    cos_zenith_angle_ratio = other[2] / pointed_at[2]
    return float(field**2 * cos_zenith_angle_ratio**STEERING_LOSS_COS_EXPONENT)


def dish_relative_gain(gain_dBi: float, pointed_at: np.ndarray, other: np.ndarray) -> float:
    """Return the relative gain of a dish that turns towards the satellite: a circular aperture.

    4 (J1(x) / x)^2 with x = k a sin(angle), 3GPP TR 38.811, 6.4.1. The radius a follows from the gain,
    G = (k a)^2. Beyond 90 degrees the level of 90 degrees is used.
    """
    cos_angle = max(float(np.dot(pointed_at, other)), 0.0)
    x = np.sqrt(10 ** (gain_dBi / 10)) * np.sqrt(1 - min(cos_angle, 1) ** 2)
    return 1.0 if x < 1e-6 else float((2 * j1(x) / x) ** 2)
