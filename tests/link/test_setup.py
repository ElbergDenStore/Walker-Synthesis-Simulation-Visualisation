"""The link set-up: how the powers it returns belong together."""

import dataclasses

import numpy as np
import pytest

from walkersim.config import BeamConfig, default_simulation_config
from walkersim.link.geometry import nadir_angle_deg, slant_range_m
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz
from walkersim.link.setup import link_setup
from walkersim.link.tx_gain import steering_loss_dB

LINK = default_simulation_config(1000e3, "delta").link
ONEWEB_LINK = dataclasses.replace(LINK, beams=BeamConfig(layout="oneweb", frequency_reuse_factor=1))


def test_beams_get_the_target_PFD():
    """At the edge of the footprint, the maximum EIRP less the steering loss is the EIRP of a beam there."""
    setup = link_setup(LINK, 1000e3, 20)
    edge_dBm_Hz = setup.max_EIRP_density_dBm_Hz - steering_loss_dB(nadir_angle_deg(1000e3, 20))
    expected_dBm_Hz = EIRP_density_for_PFD_dBm_Hz(LINK.target_PFD_dBW_m2_MHz, slant_range_m(1000e3, 20))
    np.testing.assert_allclose(edge_dBm_Hz, expected_dBm_Hz, rtol=0, atol=1e-9)

    center_beam = np.argmin(np.hypot(setup.beam_grid.u_center, setup.beam_grid.v_center))
    np.testing.assert_allclose(
        setup.beam_grid.EIRP_density_dBm_Hz[center_beam],
        EIRP_density_for_PFD_dBm_Hz(LINK.target_PFD_dBW_m2_MHz, 1000e3),
        rtol=0,
        atol=1e-9,
    )


def test_a_given_gain_is_used():
    setup = link_setup(dataclasses.replace(LINK, tx_gain_dBi=30.0), 1000e3, 20)
    assert setup.tx_gain_dBi == 30
    # 24 dB above the element's 6 dBi: 251 elements, nearest square 16 x 16
    assert setup.beam_grid.num_elements_u == 16
    assert setup.max_EIRP_dBm == setup.max_tx_power_dBm + 30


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
