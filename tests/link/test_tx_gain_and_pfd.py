"""Transmit gain and power: cases known in closed form. MATLAB's numbers are compared in tests/reference."""

import numpy as np

from walkersim.link.geometry import slant_range_m, spreading_loss_dB_m2
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz, max_tx_power_dBm
from walkersim.link.tx_gain import (
    aperture_diameter_m,
    beamwidth_deg,
    height_adjusted_tx_gain_dBi,
    num_array_elements,
    steering_loss_dB,
    tx_gain_for_nadir_beam_radius_dBi,
)


def test_the_reference_antenna_has_its_own_gain():
    np.testing.assert_allclose(height_adjusted_tx_gain_dBi(1200e3, [20, 45], 20e9), 42, rtol=1e-12)


def test_height_adjusted_gain_keeps_the_beam_size_on_the_ground():
    heights_m = np.array([500e3, 1000e3, 8000e3])
    widths_m = np.radians(beamwidth_deg(height_adjusted_tx_gain_dBi(heights_m, 20, 12e9)))
    widths_m = widths_m * slant_range_m(heights_m, 20)
    np.testing.assert_allclose(widths_m, widths_m[0], rtol=1e-12)


def test_nadir_beam_gain_and_beamwidth_are_inverse():
    # seen from 1000 km, a radius of 10 km is so small that the ground is nearly flat
    half_width_deg = beamwidth_deg(tx_gain_for_nadir_beam_radius_dBi(1000e3, 10e3)) / 2
    np.testing.assert_allclose(np.tan(np.radians(half_width_deg)), 10e3 / 1000e3, rtol=1e-4)


def test_aperture_diameter():
    # with full efficiency, a dish as wide as one wavelength has a gain of pi^2
    diameter_m = aperture_diameter_m(10 * np.log10(np.pi**2), 299_792_458, efficiency=1)
    np.testing.assert_allclose(diameter_m, 1, rtol=1e-12)


def test_the_number_of_elements_is_rounded_up():
    assert num_array_elements(5 + 10 * np.log10(15.5)) == 16


def test_steering_loss():
    np.testing.assert_allclose(steering_loss_dB([0, 60]), [0, 15 * np.log10(2)], rtol=1e-12, atol=1e-12)


def test_max_tx_power_produces_the_target_PFD_at_the_edge():
    """Follow the power forwards: from the transmitter through gain, steering loss and spreading."""
    tx_gain_dBi, bandwidth_MHz, height_m, min_elevation_deg = 38, 50, 1000e3, 20
    power_dBm = max_tx_power_dBm(-115, tx_gain_dBi, bandwidth_MHz * 1e6, height_m, min_elevation_deg)
    power_dBW_MHz = power_dBm - 30 - 10 * np.log10(bandwidth_MHz)
    sin_steering_angle = 6378.137 / 7378.137 * np.cos(np.radians(min_elevation_deg))
    steering_loss = steering_loss_dB(np.degrees(np.arcsin(sin_steering_angle)))
    EIRP_dBW_MHz = power_dBW_MHz + tx_gain_dBi - steering_loss
    PFD = EIRP_dBW_MHz - spreading_loss_dB_m2(slant_range_m(height_m, min_elevation_deg))
    np.testing.assert_allclose(PFD, -115, rtol=1e-12)


def test_EIRP_density_is_converted_from_dBW_per_MHz_to_dBm_per_Hz():
    # at d = 1 / sqrt(4 pi) the sphere around the satellite has an area of 1 m^2
    np.testing.assert_allclose(EIRP_density_for_PFD_dBm_Hz(-115, 1 / np.sqrt(4 * np.pi)), -145, rtol=1e-12)
