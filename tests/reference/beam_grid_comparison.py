"""Compare a beam grid with a MATLAB BeamGrid struct, field by field."""

from types import SimpleNamespace

import numpy as np

from tests.reference.matlab_link import BeamsOfMatlab
from walkersim.link.beams import NO_BEAM

CENTRE_TOLERANCE = 1e-12
EIRP_TOLERANCE_dB = 1e-9


def assert_same_beams(beams: BeamsOfMatlab, stored: SimpleNamespace) -> None:
    """Compare every stored field; a field of the struct that is not compared here fails too."""
    grid = beams.grid
    compared_below = {"u_center", "v_center", "BeamCenter_EIRP_dBmHz", "neighbor_idx", "Max_gain"}
    exact = {
        "OneWeb": grid.elements_face_beam,
        "Nu": grid.num_elements_u,
        "Nv": grid.num_elements_v,
        "num_beams": grid.num_beams,
        "Cos_exponent": grid.steering_loss_cos_exponent,
        "Element_gain": grid.element_gain_dBi,
    }
    assert vars(stored).keys() == exact.keys() | compared_below
    assert {name: getattr(stored, name) for name in exact} == exact

    np.testing.assert_allclose(grid.max_gain_dBi, stored.Max_gain, rtol=0, atol=EIRP_TOLERANCE_dB)
    np.testing.assert_allclose(grid.u_center, stored.u_center, rtol=0, atol=CENTRE_TOLERANCE)
    np.testing.assert_allclose(grid.v_center, stored.v_center, rtol=0, atol=CENTRE_TOLERANCE)
    np.testing.assert_allclose(
        grid.EIRP_density_dBm_Hz, stored.BeamCenter_EIRP_dBmHz, rtol=0, atol=EIRP_TOLERANCE_dB
    )
    np.testing.assert_array_equal(beams.interfering_beams, neighbours_from_matlab(stored.neighbor_idx))


def neighbours_from_matlab(neighbor_idx: np.ndarray) -> np.ndarray:
    """Convert beam numbers from 1, with NaN for no neighbour, to numbers from 0 with NO_BEAM."""
    return np.where(np.isnan(neighbor_idx), NO_BEAM, neighbor_idx - 1).astype(int)
