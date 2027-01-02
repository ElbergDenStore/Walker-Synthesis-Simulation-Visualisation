"""Equal-area users against the 11 grids that MATLAB's generate_equal_area_ues.m made."""

import numpy as np
import pytest

from tests.reference.matlab_inputs import equal_area_users as matlab_users
from walkersim.users import equal_area_users

NUM_GRIDS = 11
TOLERANCE_DEG = 1e-12


def test_every_exported_grid_is_compared(matlab_reference):
    assert len(matlab_reference("ue_grids").grids) == NUM_GRIDS


@pytest.mark.parametrize("grid_index", range(NUM_GRIDS))
def test_equal_area_users_match(matlab_reference, grid_index):
    grid = matlab_reference("ue_grids").grids[grid_index]
    west_deg, east_deg = grid.lon_range
    # The package does not repeat MATLAB's mistake of two users at one place where the Earth's ring closes.
    place_users = matlab_users if east_deg - west_deg == 360 else equal_area_users
    users = place_users(grid.lat_range, grid.lon_range, int(grid.num_ues))
    assert len(users) == grid.num_ues
    # the grid with one UE holds plain numbers instead of arrays
    expected_latitude_deg, expected_longitude_deg = np.atleast_1d(grid.lats), np.atleast_1d(grid.lons)
    assert users.latitude_deg.shape == expected_latitude_deg.shape
    assert users.longitude_deg.shape == expected_longitude_deg.shape
    np.testing.assert_allclose(users.latitude_deg, expected_latitude_deg, rtol=0, atol=TOLERANCE_DEG)
    np.testing.assert_allclose(users.longitude_deg, expected_longitude_deg, rtol=0, atol=TOLERANCE_DEG)
