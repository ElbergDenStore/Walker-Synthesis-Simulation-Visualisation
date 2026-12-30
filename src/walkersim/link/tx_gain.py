"""Transmit antenna: how much gain a satellite needs, and what that gain means for beam and antenna size."""

import numpy as np
from numpy.typing import ArrayLike

from walkersim.constants import (
    STEERING_LOSS_COS_EXPONENT,
    EARTH_RADIUS_EQUATOR_m,
    REFERENCE_TX_FREQUENCY_Hz,
    REFERENCE_TX_GAIN_dBi,
    REFERENCE_TX_ORBIT_HEIGHT_m,
    SPEED_OF_LIGHT_m_s,
)
from walkersim.link.geometry import slant_range_m, slant_range_to_ground_distance_m


def height_adjusted_tx_gain_dBi(
    orbit_height_m: ArrayLike,
    min_elevation_deg: ArrayLike,
    frequency_Hz: ArrayLike,
    earth_radius_m: float = EARTH_RADIUS_EQUATOR_m,
) -> np.ndarray:
    """Return the gain whose beams on the ground are as large as those of the reference antenna.

    The reference has 42 dBi at 20 GHz and 1200 km. With d the slant range at the minimum elevation:
    G = 42 + 20 log10(d / d_ref) + 10 log10(f / 20 GHz) (get_adjusted_tx_gain.m), with d_ref the same at
    1200 km.

    A beam's width goes with 1 / sqrt(gain), so the first correction keeps its size on the ground the same
    at every height. The second lets the gain grow with frequency, so beams are larger at lower frequencies.
    """
    distance_m = slant_range_m(orbit_height_m, min_elevation_deg, earth_radius_m)
    reference_distance_m = slant_range_m(REFERENCE_TX_ORBIT_HEIGHT_m, min_elevation_deg, earth_radius_m)
    height_correction_dB = 20 * np.log10(distance_m / reference_distance_m)
    frequency_correction_dB = 10 * np.log10(np.asarray(frequency_Hz) / REFERENCE_TX_FREQUENCY_Hz)
    return REFERENCE_TX_GAIN_dBi + height_correction_dB + frequency_correction_dB


def tx_gain_for_nadir_beam_radius_dBi(
    orbit_height_m: ArrayLike, beam_radius_m: ArrayLike, earth_radius_m: float = EARTH_RADIUS_EQUATOR_m
) -> np.ndarray:
    """Return the gain of a beam that points straight down and covers this radius along the ground.

    The half beamwidth is the nadir angle of the beam's edge, by the law of sines:
    sin(half beamwidth) = Re sin(radius / Re) / d. The gain is 4 pi / beamwidth^2
    (gain_from_nadir_beam_size.m).
    """
    distance_m = slant_range_to_ground_distance_m(orbit_height_m, beam_radius_m, earth_radius_m)
    central_angle_rad = np.asarray(beam_radius_m) / earth_radius_m
    half_beamwidth_rad = np.arcsin(earth_radius_m * np.sin(central_angle_rad) / distance_m)
    return 10 * np.log10(4 * np.pi / (2 * half_beamwidth_rad) ** 2)


def beamwidth_deg(gain_dBi: ArrayLike) -> np.ndarray:
    """Return the half-power beamwidth of an ideal aperture, sqrt(4 pi / G) radians.

    (`calc_hpbw_from_gain` in useful_formulas.m.)
    """
    return np.degrees(np.sqrt(4 * np.pi / _linear(gain_dBi)))


def aperture_diameter_m(gain_dBi: ArrayLike, frequency_Hz: ArrayLike, efficiency: float = 0.6) -> np.ndarray:
    """Return the diameter of a dish with this gain, from G = efficiency (pi D / wavelength)^2.

    An efficiency of 0.6 is typical of a parabolic reflector (`calc_antenna_size_from_gain` in
    useful_formulas.m).
    """
    wavelength_m = SPEED_OF_LIGHT_m_s / np.asarray(frequency_Hz)
    return wavelength_m / np.pi * np.sqrt(_linear(gain_dBi) / efficiency)


def num_array_elements(gain_dBi: ArrayLike, element_gain_dBi: float = 5.0) -> np.ndarray:
    """Return how many elements a phased array needs to reach this gain: G = element gain + 10 log10(N).

    A patch antenna has about 5 dBi (`calc_array_elements` in useful_formulas.m).
    """
    return np.ceil(_linear(np.asarray(gain_dBi) - element_gain_dBi)).astype(int)


def steering_loss_dB(steering_angle_deg: ArrayLike) -> np.ndarray:
    """Return the gain a flat phased array loses when it steers away from its normal.

    The gain falls as cos(angle)^1.5 (PFD_calc.m).
    """
    return -10 * STEERING_LOSS_COS_EXPONENT * np.log10(np.cos(np.radians(steering_angle_deg)))


def _linear(gain_dBi: ArrayLike) -> np.ndarray:
    """Convert decibels to a plain ratio."""
    return 10 ** (np.asarray(gain_dBi) / 10)
