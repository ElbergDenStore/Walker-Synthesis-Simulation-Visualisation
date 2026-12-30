"""Population users against what MATLAB computed from the WorldPop raster.

The raster (870 MB) is not in the repository. To run these tests, set WALKERSIM_WORLDPOP_TIF to the path of
ppp_2020_1km_Aggregated.tif. MATLAB's random numbers cannot be repeated, so only the total population and
the number of users are compared, not the positions.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from tests.reference.matlab_inputs import CANADA
from walkersim.numerics import round_half_up
from walkersim.users.population import population_users, read_population

ROWS_PER_BLOCK = 500


@pytest.fixture
def worldpop_path():
    path = os.environ.get("WALKERSIM_WORLDPOP_TIF")
    if not path:
        pytest.skip("no WorldPop raster: set WALKERSIM_WORLDPOP_TIF to ppp_2020_1km_Aggregated.tif")
    if not Path(path).is_file():
        pytest.skip(f"no WorldPop raster: WALKERSIM_WORLDPOP_TIF names {path}, which does not exist")
    return path


@pytest.mark.parametrize("region_index", [0, 1])
def test_number_of_users_follows_from_the_exported_total(matlab_reference, region_index):
    region = matlab_reference("population").regions[region_index]
    assert round_half_up(region.total_pop / region.people_per_ue) == len(region.ue_lats)


@pytest.mark.parametrize("region_index", [0, 1])
def test_total_population_and_number_of_users_match(matlab_reference, worldpop_path, region_index):
    region = matlab_reference("population").regions[region_index]
    result = population_users(
        worldpop_path, region.lat_range, region.lon_range, region.people_per_ue, seed=1, excluded_boxes=CANADA
    )
    assert result.total_population == pytest.approx(region.total_pop, rel=1e-9)
    assert len(result.users) == len(region.ue_lats)


def test_people_in_every_row_match(matlab_reference, worldpop_path):
    """The raster is read in blocks of rows because all of it would take 6 GB of memory."""
    reference = matlab_reference("population")
    for first_row in range(0, len(reference.row_lats), ROWS_PER_BLOCK):
        rows = slice(first_row, first_row + ROWS_PER_BLOCK)
        row_latitudes_deg = reference.row_lats[rows]
        cells = read_population(
            worldpop_path, (row_latitudes_deg[-1], row_latitudes_deg[0]), reference.longitude_limits
        )
        np.testing.assert_allclose(cells.latitude_deg, row_latitudes_deg, rtol=0, atol=1e-6)
        np.testing.assert_allclose(cells.people.sum(axis=1), reference.pop_per_row[rows], rtol=1e-9)
