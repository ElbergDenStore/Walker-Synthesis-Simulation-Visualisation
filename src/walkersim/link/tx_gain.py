"""Transmit antenna: how much gain a satellite needs, and what that gain means for beam and antenna size."""

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import (
    STEERING_LOSS_COS_EXPONENT,
    EARTH_RADIUS_EQUATOR_m,
    REFERENCE_TX_FREQUENCY_Hz,
    REFERENCE_TX_GAIN_dBi,
    REFERENCE_TX_ORBIT_HEIGHT_m,
)
from walkersim.geometry.satellite_view import slant_range_m


def height_adjusted_tx_gain_dBi(
    orbit_height_m: ArrayLike,
    min_elevation_deg: ArrayLike,
    frequency_Hz: ArrayLike,
    earth_radius_m: float = EARTH_RADIUS_EQUATOR_m,
) -> np.ndarray:
    """Return the gain whose beams on the ground are as large as those of the reference antenna.

    The reference has 42 dBi at 20 GHz and 1200 km. With d the slant range at the minimum elevation:
    G = 42 + 20 log10(d / d_ref) + 10 log10(f / 20 GHz) with d_ref the same at 1200 km.

    A beam's width goes with 1 / sqrt(gain), so the first correction keeps its size on the ground the same
    at every height. The second lets the gain grow with frequency, so beams are larger at lower frequencies.
    """
    distance_m = slant_range_m(orbit_height_m, min_elevation_deg, earth_radius_m)
    reference_distance_m = slant_range_m(REFERENCE_TX_ORBIT_HEIGHT_m, min_elevation_deg, earth_radius_m)
    height_correction_dB = 20 * np.log10(distance_m / reference_distance_m)
    frequency_correction_dB = 10 * np.log10(np.asarray(frequency_Hz) / REFERENCE_TX_FREQUENCY_Hz)
    return REFERENCE_TX_GAIN_dBi + height_correction_dB + frequency_correction_dB


def beamwidth_deg(gain_dBi: ArrayLike) -> np.ndarray:
    """Return the half-power beamwidth of an ideal aperture, sqrt(4 pi / G) radians.

    A round beam of this width w fills the solid angle w^2, and G = 4 pi / (solid angle).
    """
    return np.degrees(np.sqrt(4 * np.pi / _linear(gain_dBi)))


def steering_loss_dB(steering_angle_deg: ArrayLike) -> np.ndarray:
    """Return the gain a flat phased array loses when it steers away from its normal.

    The gain falls as cos(angle)^1.5: the array looks smaller from the side, and its elements radiate less
    there.
    """
    return -10 * STEERING_LOSS_COS_EXPONENT * np.log10(np.cos(np.radians(steering_angle_deg)))


def _linear(gain_dBi: ArrayLike) -> np.ndarray:
    """Convert decibels to a plain ratio."""
    return 10 ** (np.asarray(gain_dBi) / 10)
