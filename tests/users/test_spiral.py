"""Users on a spiral: even over the area, each on its own latitude, edges included."""

import numpy as np
import pytest

from walkersim.users import spiral_users


def test_every_user_has_a_latitude_of_its_own_and_both_edges_have_one() -> None:
    users = spiral_users((54.6, 83.7), (-180, 180), 2146)
    assert (users.latitude_deg[0], users.latitude_deg[-1]) == (54.6, 83.7)
    assert np.all(np.diff(users.latitude_deg) > 0)
    assert np.diff(users.latitude_deg).max() < 0.1  # rows of as many users are 1.4 degrees apart


def test_the_users_are_spread_evenly_over_the_area() -> None:
    num_ues = 10_000
    users = spiral_users((-20, 60), (-70, 30), num_ues)
    south, north = np.sin(np.radians([-20, 60]))
    counts, _, _ = np.histogram2d(
        np.sin(np.radians(users.latitude_deg)),
        users.longitude_deg,
        bins=10,
        range=[(south - 1e-9, north + 1e-9), (-70, 30)],
    )
    assert counts.sum() == num_ues
    assert np.abs(counts - 100).max() <= 5


def test_no_two_users_stand_close_together() -> None:
    users = spiral_users((54.6, 83.7), (-180, 180), 800)
    latitude, longitude = np.radians(users.latitude_deg), np.radians(users.longitude_deg)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)]
    )
    cosines = up.T @ up - 2 * np.eye(800)
    area_per_user = 2 * np.pi * (np.sin(np.radians(83.7)) - np.sin(np.radians(54.6))) / 800
    assert np.arccos(cosines.max()) > 0.5 * np.sqrt(area_per_user)


def test_one_user_cannot_stand_on_two_edges() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        spiral_users((0, 10), (0, 10), 1)
