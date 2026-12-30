"""Transmit gain and power equal get_adjusted_tx_gain.m, PFD_calc.m and gain_from_nadir_beam_size.m."""

import numpy as np

from tests.reference.matlab_link import SPHERE_RADIUS_m
from walkersim.link.pfd import max_tx_power_dBm
from walkersim.link.tx_gain import height_adjusted_tx_gain_dBi, tx_gain_for_nadir_beam_radius_dBi

TOLERANCE_dB = 1e-9


def test_height_adjusted_tx_gain(matlab_reference):
    reference = matlab_reference("link_scalars")
    height_m, frequency_Hz, elevation_deg = np.meshgrid(
        reference.heights_m, reference.frequencies_Hz, reference.elevations_deg, indexing="ij"
    )
    gain_dBi = height_adjusted_tx_gain_dBi(height_m, elevation_deg, frequency_Hz, SPHERE_RADIUS_m)
    assert gain_dBi.shape == reference.tx_gain_dBi.shape
    np.testing.assert_allclose(gain_dBi, reference.tx_gain_dBi, rtol=0, atol=TOLERANCE_dB)


def test_max_tx_power(matlab_reference):
    reference = matlab_reference("link_scalars")
    height_m, target_PFD, bandwidth_Hz, elevation_deg = np.meshgrid(
        reference.heights_m,
        reference.target_PFD_MHz,
        reference.bandwidths_Hz,
        reference.elevations_deg,
        indexing="ij",
    )
    power_dBm = max_tx_power_dBm(
        target_PFD, reference.gain_for_PFD_dBi, bandwidth_Hz, height_m, elevation_deg, SPHERE_RADIUS_m
    )
    assert power_dBm.shape == reference.max_P_tx_dBm.shape
    np.testing.assert_allclose(power_dBm, reference.max_P_tx_dBm, rtol=0, atol=TOLERANCE_dB)


def test_tx_gain_for_nadir_beam_radius(matlab_reference):
    reference = matlab_reference("link_scalars")
    height_km, radius_km = np.meshgrid(reference.nadir_heights_km, reference.nadir_radii_km, indexing="ij")
    gain_dBi = tx_gain_for_nadir_beam_radius_dBi(height_km * 1000, radius_km * 1000, SPHERE_RADIUS_m)
    assert gain_dBi.shape == reference.nadir_gain_dBi.shape
    np.testing.assert_allclose(gain_dBi, reference.nadir_gain_dBi, rtol=0, atol=TOLERANCE_dB)
