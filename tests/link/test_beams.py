"""Beam grids: which beams there are and how strong they are."""

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.satellite_view import nadir_angle_deg, slant_range_in_direction_m, slant_range_m
from walkersim.link.beams import (
    footprint_radius_uv,
    half_power_radius,
    hexagonal_beams,
    num_hexagonal_beams,
    oneweb_beams,
)
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz

HEIGHT_m = 1000e3


@pytest.mark.parametrize("tx_gain_dBi", [28, 32, 38.5])
def test_every_user_is_within_the_half_power_radius_of_a_beam(tx_gain_dBi):
    grid = hexagonal_beams(tx_gain_dBi, HEIGHT_m, 20, -115, 3)
    random = np.random.default_rng(0)
    distance = np.sin(np.radians(nadir_angle_deg(HEIGHT_m, random.uniform(20, 90, 2000))))
    angle = random.uniform(0, 2 * np.pi, 2000)
    u, v = distance * np.cos(angle), distance * np.sin(angle)
    to_nearest_beam = np.hypot(u[:, None] - grid.u_center, v[:, None] - grid.v_center).min(axis=1)
    assert to_nearest_beam.max() <= half_power_radius(grid.num_elements_u) * (1 + 1e-9)


@pytest.mark.parametrize("tx_gain_dBi", [6, 25, 32, 38.5])
def test_the_beams_can_be_counted_without_making_them(tx_gain_dBi):
    grid = hexagonal_beams(tx_gain_dBi, HEIGHT_m, 20, -115, 3)
    assert num_hexagonal_beams(tx_gain_dBi, HEIGHT_m, 20) == grid.num_beams


def test_no_beam_is_too_far_out_to_serve_anyone_within_its_half_power_radius():
    grid = hexagonal_beams(38.5, HEIGHT_m, 20, -115, 3)
    beyond_edge = np.hypot(grid.u_center, grid.v_center) - footprint_radius_uv(HEIGHT_m, 20)
    assert 0 < beyond_edge.max() <= half_power_radius(grid.num_elements_u)


@pytest.mark.parametrize("min_elevation_deg", [0, 5, 10])
def test_every_beam_is_centred_on_the_earth(min_elevation_deg):
    """At a low minimum elevation, a beam radius beyond the footprint is beyond the horizon."""
    grid = hexagonal_beams(31, HEIGHT_m, min_elevation_deg, -115, 3)
    sin_horizon = EARTH_RADIUS_EQUATOR_m / (EARTH_RADIUS_EQUATOR_m + HEIGHT_m)
    distance = np.hypot(grid.u_center, grid.v_center)
    assert footprint_radius_uv(HEIGHT_m, min_elevation_deg) + half_power_radius(16) > sin_horizon
    assert distance.max() <= sin_horizon
    assert np.all(np.isfinite(grid.EIRP_density_dBm_Hz)) and np.all(np.isfinite(grid.steering_loss_dB))


def test_beams_meet_the_PFD_target_at_their_centre_or_at_the_edge_of_the_footprint():
    grid = hexagonal_beams(32, HEIGHT_m, 20, -115, 3)
    distance = np.hypot(grid.u_center, grid.v_center)
    is_inside = distance <= footprint_radius_uv(HEIGHT_m, 20)
    inside_m = slant_range_in_direction_m(HEIGHT_m, distance[is_inside])
    np.testing.assert_allclose(
        grid.EIRP_density_dBm_Hz[is_inside], EIRP_density_for_PFD_dBm_Hz(-115, inside_m), rtol=0, atol=1e-9
    )
    at_edge_dBm_Hz = EIRP_density_for_PFD_dBm_Hz(-115, slant_range_m(HEIGHT_m, 20))
    assert 0 < np.count_nonzero(~is_inside)
    np.testing.assert_allclose(grid.EIRP_density_dBm_Hz[~is_inside], at_edge_dBm_Hz, rtol=0, atol=1e-9)


def test_oneweb_beams_touch_at_their_half_power_points():
    grid = oneweb_beams()
    np.testing.assert_allclose(np.diff(grid.v_center), 2 * half_power_radius(32), rtol=1e-12)
    np.testing.assert_array_equal(grid.v_center, -grid.v_center[::-1])
