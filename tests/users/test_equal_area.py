"""Equal-area users: properties that hold for any box. The positions are compared in tests/reference."""

import numpy as np
import pytest

from walkersim.users import equal_area_users
from walkersim.users.rounding import round_half_up


@pytest.mark.parametrize("num_ues", [1, 2, 3, 7, 100, 2146])
@pytest.mark.parametrize("latitude_limits_deg", [(0, 90), (-90, 90), (-60, 60), (54.6, 83.7)])
def test_the_requested_number_of_users_is_met_inside_the_box(latitude_limits_deg, num_ues):
    users = equal_area_users(latitude_limits_deg, (-60, 30), num_ues)
    assert len(users) == len(users.longitude_deg) == num_ues
    assert users.latitude_deg.min() >= latitude_limits_deg[0]
    assert users.latitude_deg.max() <= latitude_limits_deg[1]
    assert users.longitude_deg.min() >= -60
    assert users.longitude_deg.max() <= 30


def test_the_order_of_the_limits_does_not_matter():
    expected = equal_area_users((10, 50), (-20, 40), 50)
    actual = equal_area_users((50, 10), (40, -20), 50)
    np.testing.assert_array_equal(actual.latitude_deg, expected.latitude_deg)
    np.testing.assert_array_equal(actual.longitude_deg, expected.longitude_deg)


def test_rows_shrink_with_the_cosine_of_the_latitude():
    users = equal_area_users((0, 60), (0, 360), 10_000)
    users_on_the_equator = np.sum(users.latitude_deg == 0)
    users_at_60_degrees = np.sum(users.latitude_deg == 60)
    assert abs(users_at_60_degrees - users_on_the_equator / 2) <= 1


def test_halves_are_rounded_up_as_in_matlab():
    assert [round_half_up(value) for value in (0.4, 0.5, 1.5, 2.5, 3.49)] == [0, 1, 2, 3, 3]


@pytest.mark.parametrize("limits_and_count", [((0, 1), (0, 1), 0), ((5, 5), (0, 1), 3), ((0, 1), (5, 5), 3)])
def test_impossible_requests_are_refused(limits_and_count):
    with pytest.raises(ValueError):
        equal_area_users(*limits_and_count)
