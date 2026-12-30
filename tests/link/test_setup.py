"""The link set-up: how the powers it returns belong together."""

import dataclasses

import numpy as np
import pytest

from walkersim.config import BeamConfig, default_simulation_config
from walkersim.link.geometry import nadir_angle_deg, slant_range_m
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz, max_tx_power_dBm
from walkersim.link.setup import link_setup
from walkersim.link.tx_gain import steering_loss_dB

LINK = default_simulation_config(1000e3, "delta").link
ONEWEB_LINK = dataclasses.replace(LINK, beams=BeamConfig(layout="oneweb", frequency_reuse_factor=1))


def test_the_strongest_beam_is_the_one_at_the_edge_of_the_footprint():
    """Follow its power to the ground: gain of the array, less the steering loss, spread over the sphere."""
    setup = link_setup(LINK, 1000e3, 20)
    edge_dBm_Hz = EIRP_density_for_PFD_dBm_Hz(LINK.target_PFD_dBW_m2_MHz, slant_range_m(1000e3, 20))
    np.testing.assert_allclose(setup.max_EIRP_density_dBm_Hz, edge_dBm_Hz, rtol=0, atol=1e-9)
    assert setup.max_EIRP_density_dBm_Hz == setup.beam_grid.EIRP_density_dBm_Hz.max()

    # 50 MHz in three channels
    band_dB_Hz = 10 * np.log10(50e6 / 3)
    np.testing.assert_allclose(setup.max_EIRP_dBm - setup.max_EIRP_density_dBm_Hz, band_dB_Hz)

    # The closed formula is for a beam centred on the edge, at 54.3 degrees. The grid has beams up to a beam
    # radius further out, at 56.5 degrees, which have 0.35 dB more steering loss.
    edge_power_dBm = max_tx_power_dBm(
        LINK.target_PFD_dBW_m2_MHz, setup.tx_gain_dBi, LINK.beam_bandwidth_Hz, 1000e3, 20
    )
    assert 0 < setup.max_tx_power_dBm - edge_power_dBm < 0.4
    steering_loss = steering_loss_dB(nadir_angle_deg(1000e3, 20))
    np.testing.assert_allclose(edge_power_dBm + setup.tx_gain_dBi - steering_loss, setup.max_EIRP_dBm)


def test_the_reuse_factor_changes_the_power_of_a_beam_but_not_its_density():
    one, three = (
        link_setup(
            dataclasses.replace(LINK, beams=BeamConfig(layout="hexagonal", frequency_reuse_factor=factor)),
            1000e3,
            20,
        )
        for factor in (1, 3)
    )
    np.testing.assert_array_equal(one.beam_grid.EIRP_density_dBm_Hz, three.beam_grid.EIRP_density_dBm_Hz)
    assert one.max_tx_power_dBm - three.max_tx_power_dBm == pytest.approx(10 * np.log10(3))


def test_a_given_gain_is_used():
    setup = link_setup(dataclasses.replace(LINK, tx_gain_dBi=30.0), 1000e3, 20)
    # 24 dB above the element's 6 dBi: 251 elements, nearest square 16 x 16
    assert setup.beam_grid.num_elements_u == 16
    assert setup.tx_gain_dBi == pytest.approx(6 + 10 * np.log10(256))


def test_oneweb_setup():
    setup = link_setup(ONEWEB_LINK, 1_200_000, 20)
    assert setup.beam_grid.num_beams == 16
    assert setup.max_EIRP_density_dBm_Hz == setup.beam_grid.EIRP_density_dBm_Hz.max()
    np.testing.assert_allclose(setup.max_tx_power_dBm + setup.beam_grid.max_gain_dBi, setup.max_EIRP_dBm)


def test_oneweb_beams_refuse_another_height_or_reuse_factor():
    with pytest.raises(ValueError, match="orbit_height_m"):
        link_setup(ONEWEB_LINK, 1_000_000, 20)
    reuse_3 = dataclasses.replace(LINK, beams=BeamConfig(layout="oneweb", frequency_reuse_factor=3))
    with pytest.raises(ValueError, match="frequency_reuse_factor"):
        link_setup(reuse_3, 1_200_000, 20)
