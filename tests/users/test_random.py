"""Random users: inside the box, repeatable, and uniform over its area."""

import numpy as np
from scipy.stats import kstest

from walkersim.users import random_users

LATITUDE_LIMITS_DEG = (54.6, 83.7)
LONGITUDE_LIMITS_DEG = (-60, 30)


def test_users_lie_inside_the_box():
    users = random_users(LATITUDE_LIMITS_DEG, LONGITUDE_LIMITS_DEG, 1000, seed=1)
    assert len(users) == len(users.longitude_deg) == 1000
    assert users.latitude_deg.min() >= 54.6 and users.latitude_deg.max() <= 83.7
    assert users.longitude_deg.min() >= -60 and users.longitude_deg.max() <= 30


def test_the_seed_decides_the_positions():
    first, again, other = (
        random_users(LATITUDE_LIMITS_DEG, LONGITUDE_LIMITS_DEG, 10, seed) for seed in (1, 1, 2)
    )
    np.testing.assert_array_equal(first.latitude_deg, again.latitude_deg)
    np.testing.assert_array_equal(first.longitude_deg, again.longitude_deg)
    assert not np.any(first.latitude_deg == other.latitude_deg)


def test_users_are_uniform_over_the_area():
    users = random_users(LATITUDE_LIMITS_DEG, LONGITUDE_LIMITS_DEG, 20_000, seed=1)
    sin_south, sin_north = np.sin(np.radians(LATITUDE_LIMITS_DEG))
    share_of_area_to_the_south = (np.sin(np.radians(users.latitude_deg)) - sin_south) / (
        sin_north - sin_south
    )
    share_of_area_to_the_west = (users.longitude_deg + 60) / 90
    assert kstest(share_of_area_to_the_south, "uniform").pvalue > 0.01
    assert kstest(share_of_area_to_the_west, "uniform").pvalue > 0.01
