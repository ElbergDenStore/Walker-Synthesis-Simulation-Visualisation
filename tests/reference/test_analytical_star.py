"""The analytical Walker Star equals calculate_walker_star.m in every exported case, as exact integers."""

import numpy as np
import pytest

from walkersim.synthesis.analytical import sweep_walker_star

NUM_CASES = 8


def sweep_case(reference, case):
    parameters = reference.cases_min_latitude_min_elevation_inclination
    assert len(parameters) == NUM_CASES
    return sweep_walker_star(reference.heights_km * 1000, *parameters[case].tolist())


@pytest.mark.parametrize("case", range(NUM_CASES))
def test_designs_equal_matlab_at_every_height(matlab_reference, case):
    reference = matlab_reference("analytical_star")
    sweep = sweep_case(reference, case)

    # Where no design exists, MATLAB returns Inf planes, 0 satellites per plane and Inf in total.
    np.testing.assert_array_equal(np.nan_to_num(sweep.num_planes, nan=np.inf), reference.planes[case])
    np.testing.assert_array_equal(np.nan_to_num(sweep.sats_per_plane, nan=0), reference.sats_per_plane[case])
    np.testing.assert_array_equal(np.nan_to_num(sweep.total_sats, nan=np.inf), reference.total_sats[case])


def test_inclination_defaults_to_polar(matlab_reference):
    reference = matlab_reference("analytical_star")
    sweep = sweep_walker_star(reference.heights_km * 1000, 54 + 35 / 60, 20)
    np.testing.assert_array_equal(sweep.total_sats, reference.total_sats_default_inclination)
