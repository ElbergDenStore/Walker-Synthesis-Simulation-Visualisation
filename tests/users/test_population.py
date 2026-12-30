"""The population reader and the users drawn from it, on small rasters written by the tests."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from walkersim.config import ExcludedBox
from walkersim.users.population import (
    population_users,
    read_population,
)

NODATA = -99999.0

# 1 degree per cell
NORTH_WEST_CORNER_60N_10E = from_origin(10, 60, 1, 1)

# rows from north to south
PEOPLE = np.array(
    [
        [NODATA, 100, 200, 300],
        [400, np.nan, 0, 500],
        [600, 700, -5, 800],
    ],
    dtype=np.float32,
)
PEOPLE_WITHOUT_GAPS = np.array([[0, 100, 200, 300], [400, 0, 0, 500], [600, 700, 0, 800]])


def write_raster(path, people, transform=NORTH_WEST_CORNER_60N_10E, nodata=NODATA):
    height, width = people.shape
    profile = dict(driver="GTiff", height=height, width=width, count=1, dtype=people.dtype)
    with rasterio.open(path, "w", crs="EPSG:4326", transform=transform, nodata=nodata, **profile) as raster:
        raster.write(people, 1)
    return path


@pytest.fixture
def raster_path(tmp_path):
    return write_raster(tmp_path / "people.tif", PEOPLE)


@pytest.mark.parametrize("box", [((57, 60), (10, 14)), ((-90, 90), (-180, 180))])
def test_the_whole_raster_is_read_with_gaps_as_zero(raster_path, box):
    cells = read_population(raster_path, *box)
    np.testing.assert_array_equal(cells.people, PEOPLE_WITHOUT_GAPS)
    np.testing.assert_allclose(cells.latitude_deg, [59.5, 58.5, 57.5], rtol=0, atol=1e-12)
    np.testing.assert_allclose(cells.longitude_deg, [10.5, 11.5, 12.5, 13.5], rtol=0, atol=1e-12)


def test_negative_numbers_count_as_nobody_without_a_nodata_value(tmp_path):
    path = write_raster(tmp_path / "no_nodata.tif", PEOPLE, nodata=None)
    np.testing.assert_array_equal(read_population(path, (57, 60), (10, 14)).people, PEOPLE_WITHOUT_GAPS)


def test_a_positive_nodata_value_counts_as_nobody(tmp_path):
    path = write_raster(tmp_path / "positive.tif", np.array([[65535, 7]], dtype=np.uint16), nodata=65535)
    np.testing.assert_array_equal(read_population(path, (59, 60), (10, 12)).people, [[0, 7]])


def test_cells_partly_inside_the_box_are_read(raster_path):
    cells = read_population(raster_path, (57.9, 58.1), (11.9, 13.1))
    np.testing.assert_array_equal(cells.people, PEOPLE_WITHOUT_GAPS[1:, 1:])
    np.testing.assert_allclose(cells.latitude_deg, [58.5, 57.5], rtol=0, atol=1e-12)
    np.testing.assert_allclose(cells.longitude_deg, [11.5, 12.5, 13.5], rtol=0, atol=1e-12)


def test_a_box_on_cell_boundaries_reads_no_neighbours(raster_path):
    cells = read_population(raster_path, (58, 59), (11, 13))
    np.testing.assert_array_equal(cells.people, PEOPLE_WITHOUT_GAPS[1:2, 1:3])


def test_cells_may_be_wider_than_high(tmp_path):
    people = np.array([[1, 2], [3, 4]], dtype=np.float32)
    transform = from_origin(10, 60, 2, 0.5)
    path = write_raster(tmp_path / "wide.tif", people, transform)
    cells = read_population(path, (59, 59.5), (12, 14))
    np.testing.assert_array_equal(cells.people, [[4]])
    np.testing.assert_allclose((cells.latitude_deg[0], cells.longitude_deg[0]), (59.25, 13), atol=1e-12)


def test_a_box_outside_the_raster_is_refused(raster_path):
    with pytest.raises(ValueError, match="outside the population raster"):
        read_population(raster_path, (0, 10), (10, 14))


def test_total_and_number_of_users_follow_from_the_people(raster_path):
    result = population_users(raster_path, (57, 60), (10, 14), people_per_ue=1000, seed=1)
    assert result.total_population == 3600
    assert len(result.users) == len(result.users.longitude_deg) == 4


def test_users_are_drawn_in_proportion_to_the_people(raster_path):
    users = population_users(raster_path, (57, 60), (10, 14), people_per_ue=0.1, seed=1).users
    rows = np.floor(60 - users.latitude_deg).astype(int)
    columns = np.floor(users.longitude_deg - 10).astype(int)
    users_per_cell = np.zeros(PEOPLE.shape)
    np.add.at(users_per_cell, (rows, columns), 1)

    assert np.all(users_per_cell[PEOPLE_WITHOUT_GAPS == 0] == 0)
    expected = PEOPLE_WITHOUT_GAPS / 0.1
    assert np.all(np.abs(users_per_cell - expected) <= 4 * np.sqrt(expected))


def test_users_fill_their_cell_and_stay_in_it(tmp_path):
    """One cell, 0.5 degrees high and 2 wide."""
    people = np.array([[5000]], dtype=np.float32)
    path = write_raster(tmp_path / "one.tif", people, from_origin(10, 60, 2, 0.5))
    users = population_users(path, (59.5, 60), (10, 12), people_per_ue=1, seed=1).users
    assert (users.latitude_deg.min(), users.latitude_deg.max()) == pytest.approx((59.5, 60), abs=0.005)
    assert (users.longitude_deg.min(), users.longitude_deg.max()) == pytest.approx((10, 12), abs=0.02)
    assert users.latitude_deg.min() >= 59.5 and users.latitude_deg.max() <= 60
    assert users.longitude_deg.min() >= 10 and users.longitude_deg.max() <= 12


def test_the_seed_decides_the_positions(raster_path):
    first, again, other = (
        population_users(raster_path, (57, 60), (10, 14), people_per_ue=100, seed=seed).users
        for seed in (1, 1, 2)
    )
    np.testing.assert_array_equal(first.latitude_deg, again.latitude_deg)
    np.testing.assert_array_equal(first.longitude_deg, again.longitude_deg)
    assert not np.any(first.latitude_deg == other.latitude_deg)


def test_a_box_without_people_is_refused(raster_path):
    with pytest.raises(ValueError, match="nobody lives"):
        population_users(raster_path, (59.2, 59.8), (10.2, 10.8), people_per_ue=1, seed=1)


def test_nobody_lives_in_an_excluded_box(tmp_path):
    """Two rows of 10-degree cells centred on 80 and 70 degrees north, 80 to 50 degrees west."""
    people = np.array([[1, 2, 4, 8], [16, 32, 64, 128]], dtype=np.float32)
    path = write_raster(tmp_path / "north.tif", people, from_origin(-85, 85, 10, 10))
    box = (65, 85), (-85, -45)
    excluded = (
        ExcludedBox(latitude_range_deg=(0, 75), longitude_range_deg=(-180, -55)),
        ExcludedBox(latitude_range_deg=(75, 90), longitude_range_deg=(-180, -75)),
    )
    assert population_users(path, *box, people_per_ue=1, seed=1).total_population == 255
    fewer = population_users(path, *box, people_per_ue=1, seed=1, excluded_boxes=excluded)
    assert fewer.total_population == 2 + 4 + 8 + 128
