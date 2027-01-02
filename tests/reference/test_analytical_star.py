"""The analytical Walker Star equals calculate_walker_star.m in every exported case, as exact integers."""

import numpy as np
import pytest

from tests.reference.matlab_inputs import walker_star_design

NUM_CASES = 8


def designs_of(reference, case):
    parameters = reference.cases_min_latitude_min_elevation_inclination
    assert len(parameters) == NUM_CASES
    return [walker_star_design(height_km * 1000, *parameters[case]) for height_km in reference.heights_km]


@pytest.mark.parametrize("case", range(NUM_CASES))
def test_designs_equal_matlab_at_every_height(matlab_reference, case):
    reference = matlab_reference("analytical_star")
    # Where no design exists, MATLAB returns Inf planes, 0 satellites per plane and Inf in total.
    sizes = [
        (np.inf, 0, np.inf) if design is None else (design.num_planes, design.sats_per_plane, design.num_sats)
        for design in designs_of(reference, case)
    ]
    expected = (reference.planes[case], reference.sats_per_plane[case], reference.total_sats[case])
    np.testing.assert_array_equal(sizes, np.column_stack(expected))


def test_inclination_defaults_to_polar(matlab_reference):
    reference = matlab_reference("analytical_star")
    designs = [walker_star_design(height_km * 1000, 54 + 35 / 60, 20) for height_km in reference.heights_km]
    np.testing.assert_array_equal(
        [design.num_sats for design in designs], reference.total_sats_default_inclination
    )
