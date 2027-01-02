"""Equal-area users: properties that hold for any box. The positions are compared in tests/reference."""

import numpy as np
import pytest

from walkersim.users import equal_area_users


@pytest.mark.parametrize("num_ues", [1, 2, 3, 7, 100, 2146])
@pytest.mark.parametrize("latitude_range_deg", [(0, 90), (-90, 90), (-60, 60), (54.6, 83.7)])
def test_the_requested_number_of_users_is_met_inside_the_box(latitude_range_deg, num_ues):
    users = equal_area_users(latitude_range_deg, (-60, 30), num_ues)
    assert len(users) == len(users.longitude_deg) == num_ues
    assert users.latitude_deg.min() >= latitude_range_deg[0]
    assert users.latitude_deg.max() <= latitude_range_deg[1]
    assert users.longitude_deg.min() >= -60
    assert users.longitude_deg.max() <= 30


def test_the_order_within_a_range_does_not_matter():
    expected = equal_area_users((10, 50), (-20, 40), 50)
    actual = equal_area_users((50, 10), (40, -20), 50)
    np.testing.assert_array_equal(actual.latitude_deg, expected.latitude_deg)
    np.testing.assert_array_equal(actual.longitude_deg, expected.longitude_deg)


def test_rows_shrink_with_the_cosine_of_the_latitude():
    users = equal_area_users((0, 60), (0, 360), 10_000)
    users_on_the_equator = np.sum(users.latitude_deg == 0)
    users_at_60_degrees = np.sum(users.latitude_deg == 60)
    assert abs(users_at_60_degrees - users_on_the_equator / 2) <= 1


@pytest.mark.parametrize("num_ues", [1, 7, 200, 2146])
def test_around_the_whole_earth_no_two_users_share_a_place(num_ues):
    users = equal_area_users((54.6, 83.7), (-180, 180), num_ues)
    assert len(users) == num_ues
    assert users.longitude_deg.max() < 180
    assert len(set(zip(users.latitude_deg, users.longitude_deg, strict=True))) == num_ues
    southern_row_deg = users.longitude_deg[users.latitude_deg == users.latitude_deg.min()]
    gaps_deg = np.diff(np.append(southern_row_deg, southern_row_deg[0] + 360))
    np.testing.assert_allclose(gaps_deg, 360 / len(southern_row_deg))


@pytest.mark.parametrize("ranges_and_count", [((0, 1), (0, 1), 0), ((5, 5), (0, 1), 3), ((0, 1), (5, 5), 3)])
def test_impossible_requests_are_refused(ranges_and_count):
    with pytest.raises(ValueError):
        equal_area_users(*ranges_and_count)
