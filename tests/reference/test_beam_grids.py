"""The beam grids equal those of calculate_hexagonal_beams.m and calculate_oneweb_beams.m."""

import numpy as np
import pytest

from tests.reference.beam_grid_comparison import assert_same_beams, neighbours_from_matlab
from tests.reference.matlab_link import BeamsOfMatlab, hexagonal_beams_of_matlab
from walkersim.link.beams import NO_BEAM, oneweb_beams

NUM_HEXAGONAL_CASES = 7


def beams_of_case(case):
    return hexagonal_beams_of_matlab(
        case.G_tx_dBi, case.orbit_height_m, case.min_elevation_deg, case.target_PFD, int(case.FRF)
    )


def test_every_exported_grid_is_compared(matlab_reference):
    assert len(matlab_reference("beam_grids").hexagonal) == NUM_HEXAGONAL_CASES


@pytest.mark.parametrize("case_index", range(NUM_HEXAGONAL_CASES))
def test_hexagonal_beams(matlab_reference, case_index):
    case = matlab_reference("beam_grids").hexagonal[case_index]
    assert_same_beams(beams_of_case(case), case.BeamGrid)


@pytest.mark.parametrize("case_index", range(NUM_HEXAGONAL_CASES))
def test_matlab_neighbours_share_the_channel_of_their_beam(matlab_reference, case_index):
    """MATLAB does not store the channels, only the neighbours that follow from them."""
    case = matlab_reference("beam_grids").hexagonal[case_index]
    channel = beams_of_case(case).grid.channel
    neighbours = neighbours_from_matlab(case.BeamGrid.neighbor_idx)
    assert neighbours.min() >= 0
    np.testing.assert_array_equal(channel[neighbours], np.broadcast_to(channel[:, None], neighbours.shape))
    np.testing.assert_array_equal(np.unique(channel), np.arange(case.FRF))


def test_oneweb_beams(matlab_reference):
    """MATLAB counts only the beams next to each other as interference. The beams at the ends have one."""
    beam = np.arange(16)
    neighbours = np.stack([beam - 1, beam + 1], axis=1)
    neighbours[0] = 1, NO_BEAM
    neighbours[-1] = 14, NO_BEAM
    assert_same_beams(BeamsOfMatlab(oneweb_beams(), neighbours), matlab_reference("beam_grids").oneweb)


def test_beam_grid_of_the_link_kernel_reference(matlab_reference):
    """The inputs are those of `export_link_kernels` in data/export_matlab_reference.txt."""
    reference = matlab_reference("link_kernels")
    tx_gain_dBi = matlab_reference("beam_grids").hexagonal[0].G_tx_dBi
    beams = hexagonal_beams_of_matlab(tx_gain_dBi, 1_000_000, 20, -125, 3)
    assert_same_beams(beams, reference.link_cfg.BeamGrid)
