"""The link set-up against the configurations stored with MATLAB's simulator runs."""

import dataclasses

import numpy as np
import pytest

from tests.reference.beam_grid_comparison import assert_same_beams
from tests.reference.matlab_link import (
    BeamsOfMatlab,
    link_setup_of_default_config,
    link_setup_of_matlab,
    nearest_co_channel_beams,
)
from walkersim.config import default_simulation_config
from walkersim.link.setup import LinkSetup

TOLERANCE_dB = 1e-9


def beams_of(setup: LinkSetup) -> BeamsOfMatlab:
    return BeamsOfMatlab(setup.beam_grid, nearest_co_channel_beams(setup.beam_grid))


@pytest.mark.parametrize("band", ["ku", "ka", "fr1"])
@pytest.mark.parametrize("kind", ["delta", "star"])
def test_setup_of_the_default_runs(matlab_reference, kind, band):
    stored = getattr(matlab_reference("simulator_link"), f"default_walker{kind}_{band}_fast").Cfg.DL
    config = default_simulation_config(1000e3, kind, "medium", "short", band)
    link, height_m, elevation_deg = config.link, config.constellation.orbit_height_m, config.min_elevation_deg
    setup = link_setup_of_default_config(link, height_m, elevation_deg)

    actual_dB = [
        setup.tx_gain_dBi,
        setup.max_tx_power_dBm,
        setup.max_EIRP_dBm,
        setup.max_EIRP_density_dBm_Hz,
    ]
    expected_dB = [stored.G_tx, stored.Max_P_tx_dBm, stored.Max_EIRP_dBm, stored.Max_EIRP_dBm_Hz]
    np.testing.assert_allclose(actual_dB, expected_dB, rtol=0, atol=TOLERANCE_dB)
    assert_same_beams(beams_of(setup), stored.BeamGrid)


@pytest.mark.parametrize("backend", ["toolbox", "fast"])
def test_setup_of_the_example_runs(matlab_reference, backend):
    """run_constellation_simulation_example.m passes the target PFD."""
    stored = getattr(matlab_reference("simulator_link"), f"example_star_{backend}").Cfg
    link = dataclasses.replace(
        default_simulation_config(1000e3, "star").link,
        bandwidth_Hz=stored.DL.B,
        target_PFD_dBW_m2_MHz=stored.Target_PFD_MHz,
    )
    setup = link_setup_of_matlab(link, stored.Orbit_height, stored.Min_elevation_UE)
    np.testing.assert_allclose(setup.tx_gain_dBi, stored.DL.G_tx, rtol=0, atol=TOLERANCE_dB)
    assert_same_beams(beams_of(setup), stored.DL.BeamGrid)
