"""The beam grids equal those of calculate_hexagonal_beams.m and calculate_oneweb_beams.m."""

import numpy as np
import pytest

from tests.reference.beam_grid_comparison import assert_same_beam_grid, neighbours_from_matlab
from walkersim.link.beams import hexagonal_beams, oneweb_beams

NUM_HEXAGONAL_CASES = 7


def grid_of_case(case):
    return hexagonal_beams(
        case.G_tx_dBi, case.orbit_height_m, case.min_elevation_deg, case.target_PFD, int(case.FRF)
    )


def test_every_exported_grid_is_compared(matlab_reference):
    assert len(matlab_reference("beam_grids").hexagonal) == NUM_HEXAGONAL_CASES


@pytest.mark.parametrize("case_index", range(NUM_HEXAGONAL_CASES))
def test_hexagonal_beams(matlab_reference, case_index):
    case = matlab_reference("beam_grids").hexagonal[case_index]
    assert_same_beam_grid(grid_of_case(case), case.BeamGrid)


@pytest.mark.parametrize("case_index", range(NUM_HEXAGONAL_CASES))
def test_matlab_neighbours_share_the_channel_of_their_beam(matlab_reference, case_index):
    """MATLAB does not store the channels, only the neighbours that follow from them."""
    case = matlab_reference("beam_grids").hexagonal[case_index]
    channel = grid_of_case(case).channel
    neighbours = neighbours_from_matlab(case.BeamGrid.neighbor_idx)
    assert neighbours.min() >= 0
    np.testing.assert_array_equal(channel[neighbours], np.broadcast_to(channel[:, None], neighbours.shape))
    np.testing.assert_array_equal(np.unique(channel), np.arange(case.FRF))


def test_oneweb_beams(matlab_reference):
    assert_same_beam_grid(oneweb_beams(), matlab_reference("beam_grids").oneweb)


def test_beam_grid_of_the_link_kernel_reference(matlab_reference):
    """The inputs are those of `export_link_kernels` in port/export_matlab_reference.m."""
    reference = matlab_reference("link_kernels")
    tx_gain_dBi = matlab_reference("beam_grids").hexagonal[0].G_tx_dBi
    grid = hexagonal_beams(tx_gain_dBi, 1_000_000, 20, -125, 3)
    assert_same_beam_grid(grid, reference.link_cfg.BeamGrid)
