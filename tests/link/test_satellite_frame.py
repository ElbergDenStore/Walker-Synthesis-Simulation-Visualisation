"""The axes of a satellite, and that its beams stay fixed to it."""

import numpy as np
import pytest

from walkersim.constants import EARTH_ROTATION_RATE_rad_s
from walkersim.reference.satellite_frame import direction_to_user, satellite_axes

RADIUS_m = 7.378137e6
EARTH_RADIUS_m = 6.378137e6
SPEED_m_s = 7350.0
ABOVE_EQUATOR = np.array([RADIUS_m, 0, 0])
"""Above 0 N, 0 E: there x is up, y east and z north."""


def ecef_velocity(inertial_m_s: np.ndarray, position_m: np.ndarray) -> np.ndarray:
    """Return the velocity seen from the turning Earth."""
    return inertial_m_s - np.cross([0, 0, EARTH_ROTATION_RATE_rad_s], position_m)


def test_a_satellite_that_flies_north_has_u_to_the_north_and_v_to_the_east() -> None:
    velocity_m_s = ecef_velocity(np.array([0, 0, SPEED_m_s]), ABOVE_EQUATOR)
    along, across, down = satellite_axes(ABOVE_EQUATOR, velocity_m_s)
    np.testing.assert_allclose(along, [0, 0, 1], atol=1e-15)
    np.testing.assert_allclose(across, [0, 1, 0], atol=1e-15)
    np.testing.assert_allclose(down, [-1, 0, 0], atol=1e-15)


def test_the_axes_follow_the_orbit_and_not_the_ground_track() -> None:
    """The Earth moves east below a polar orbit with 0.54 km/s at its height, so the track on the ground is
    4.2 degrees away from north. The satellite is not turned with it."""
    velocity_m_s = ecef_velocity(np.array([0, 0, SPEED_m_s]), ABOVE_EQUATOR)
    track_deg = np.degrees(np.arctan2(velocity_m_s[1], velocity_m_s[2]))
    assert track_deg == pytest.approx(-4.19, abs=0.01)
    along, _, _ = satellite_axes(ABOVE_EQUATOR, velocity_m_s)
    assert along[1] == pytest.approx(0, abs=1e-15)


def test_a_climbing_satellite_still_looks_straight_down() -> None:
    along, across, down = satellite_axes(ABOVE_EQUATOR, np.array([50.0, 3000, 6000]))
    np.testing.assert_allclose(down, [-1, 0, 0], atol=1e-15)
    axes = np.array([along, across, down])
    np.testing.assert_allclose(axes @ axes.T, np.eye(3), atol=1e-15)
    np.testing.assert_allclose(np.cross(along, across), down, atol=1e-15)


def test_the_direction_has_the_sine_of_the_nadir_angle_as_length() -> None:
    """A user 10 degrees north of the point below: the triangle with the Earth's centre gives the angle."""
    velocity_m_s = ecef_velocity(np.array([0, 0, SPEED_m_s]), ABOVE_EQUATOR)
    angle = np.radians(10)
    user_m = EARTH_RADIUS_m * np.array([np.cos(angle), 0, np.sin(angle)])
    u, v = direction_to_user(ABOVE_EQUATOR, velocity_m_s, user_m)
    nadir_angle = np.arctan2(EARTH_RADIUS_m * np.sin(angle), RADIUS_m - EARTH_RADIUS_m * np.cos(angle))
    assert (u, v) == pytest.approx((np.sin(nadir_angle), 0), abs=1e-15)


def test_near_the_pole_the_beams_do_not_turn_with_the_meridian_of_the_user() -> None:
    """Two users on opposite sides of the pole, 200 km from it, each see a satellite above the pole towards
    the pole, in the north. They are 400 km apart, and the satellite sees them in opposite directions."""
    above_pole = np.array([0, 0, RADIUS_m])
    velocity_m_s = np.array([SPEED_m_s, 0, 0])
    from_pole = 200e3 / EARTH_RADIUS_m
    users_m = EARTH_RADIUS_m * np.array(
        [[np.sin(from_pole), 0, np.cos(from_pole)], [-np.sin(from_pole), 0, np.cos(from_pole)]]
    )
    u, v = direction_to_user(above_pole, velocity_m_s, users_m)
    assert u[0] == pytest.approx(-u[1]) and u[0] > 0.19
    np.testing.assert_allclose(v, 0, atol=1e-15)
