"""The space in which users can see satellites: nothing visible is outside it, and it is not too large."""

from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim import _core
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.propagation import kepler_propagator, walker_delta_orbits
from walkersim.reference.visibility import service_history
from walkersim.users import random_users

LOWEST_ORBIT_m = EARTH_RADIUS_EQUATOR_m + 300e3
HIGHEST_ORBIT_m = EARTH_RADIUS_EQUATOR_m + 2000e3


def height_above_plane_m(
    satellites_m: np.ndarray, latitude_deg: np.ndarray, longitude_deg: np.ndarray, min_elevation_deg: float
) -> np.ndarray:
    """Return how far each satellite is inside the space that these users can see."""
    up, height_m = _core.space_visible_from(
        latitude_deg, longitude_deg, min_elevation_deg, LOWEST_ORBIT_m, HIGHEST_ORBIT_m
    )
    return satellites_m @ np.array(up) - height_m


def satellites_at_elevation(
    latitude_deg: float, longitude_deg: float, elevation_deg: float, distance_m: float
) -> np.ndarray:
    """Return satellites in 72 directions around one user, all at this elevation, `[satellite, xyz]`.

    They are at `distance_m` from the Earth's centre.
    """
    user_m = _core.geodetic_to_ecef([[latitude_deg, longitude_deg, 0.0]])[0]
    latitude, longitude, elevation = np.deg2rad([latitude_deg, longitude_deg, elevation_deg])
    up = np.array(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)]
    )
    east = np.array([-np.sin(longitude), np.cos(longitude), 0])
    north = np.cross(up, east)
    azimuth = np.deg2rad(np.arange(0, 360, 5))[:, None]
    direction = np.sin(elevation) * up + np.cos(elevation) * (
        np.cos(azimuth) * north + np.sin(azimuth) * east
    )
    # |user + range * direction| = distance, solved for the range.
    along = direction @ user_m
    slant_range_m = -along + np.sqrt(along**2 + distance_m**2 - user_m @ user_m)
    return user_m + slant_range_m[:, None] * direction


@pytest.mark.parametrize("min_elevation_deg", [-5.0, 0.0, 20.0, 60.0, 89.0])
@pytest.mark.parametrize("spread_deg", [0.0, 3.0, 40.0, 180.0])
def test_no_satellite_at_the_elevation_limit_is_left_out(min_elevation_deg: float, spread_deg: float) -> None:
    random = np.random.default_rng(1)
    for _ in range(20):
        latitude_deg = np.clip(random.uniform(-90, 90) + random.uniform(-1, 1, 16) * spread_deg, -90, 90)
        longitude_deg = random.uniform(-180, 180) + random.uniform(-1, 1, 16) * spread_deg
        for user in zip(latitude_deg, longitude_deg, strict=True):
            for distance_m in (LOWEST_ORBIT_m, HIGHEST_ORBIT_m):
                satellites_m = satellites_at_elevation(*user, min_elevation_deg, distance_m)
                margin_m = height_above_plane_m(satellites_m, latitude_deg, longitude_deg, min_elevation_deg)
                assert margin_m.min() > 0


def test_the_space_of_one_user_is_hardly_larger_than_what_that_user_sees() -> None:
    """Otherwise it would leave out little. A satellite 1 degree lower than the limit is outside."""
    for latitude_deg in (-90.0, 0.0, 45.0):
        user = (latitude_deg, 10.0)
        too_low_m = satellites_at_elevation(*user, 19.0, HIGHEST_ORBIT_m)
        up, height_m = _core.space_visible_from(*np.transpose([user]), 20.0, HIGHEST_ORBIT_m, HIGHEST_ORBIT_m)
        assert (too_low_m @ np.array(up)).max() < height_m


@pytest.mark.parametrize("latitude_deg", [0.0, 90.0])
def test_users_on_opposite_sides_of_the_earth_leave_nothing_visible_out(latitude_deg: float) -> None:
    """Their directions cancel out, so they have no middle."""
    users = np.array([latitude_deg, -latitude_deg]), np.array([0.0, 180.0])
    for user in zip(*users, strict=True):
        satellites_m = satellites_at_elevation(*user, 20.0, HIGHEST_ORBIT_m)
        assert height_above_plane_m(satellites_m, *users, 20.0).min() > 0


@pytest.mark.parametrize("latitude_range_deg", [(-90, 90), (60, 62)])
@pytest.mark.parametrize("min_elevation_deg", [0.0, 25.0])
def test_simulation_sees_what_the_twin_sees_among_all_satellites(
    latitude_range_deg: tuple[float, float], min_elevation_deg: float
) -> None:
    propagator = kepler_propagator(
        walker_delta_orbits(700e3, 70.0, 8, 12, 3), datetime(2025, 6, 1, tzinfo=UTC)
    )
    users = random_users(latitude_range_deg, (-180, 180), 100, seed=3)
    times_s = np.arange(60) * 60.0
    service = simulate_service(
        propagator, users.latitude_deg, users.longitude_deg, times_s, min_elevation_deg
    )
    twin = service_history(
        propagator.positions_ecef(times_s), users.latitude_deg, users.longitude_deg, min_elevation_deg
    )
    np.testing.assert_array_equal(service.num_visible, twin.num_visible)
    np.testing.assert_array_equal(service.serving_satellite, twin.serving_satellite)
