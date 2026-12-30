"""Beam grids: properties that hold for any grid. MATLAB's grids are compared in tests/reference."""

import numpy as np
import pytest

from walkersim.link.beams import (
    NO_BEAM,
    half_power_radius,
    hexagonal_beams,
    num_hexagonal_beams,
    oneweb_beams,
)
from walkersim.link.geometry import nadir_angle_deg

HEIGHT_m = 1000e3


def spacing_in_beam_radii(grid):
    """Return how far each beam's nearest co-channel neighbour is."""
    nearest = grid.co_channel_neighbours[:, 0]
    distance = np.hypot(grid.u_center - grid.u_center[nearest], grid.v_center - grid.v_center[nearest])
    return distance / half_power_radius(grid.num_elements_u)


@pytest.mark.parametrize("reuse_factor, spacing", [(1, np.sqrt(3)), (3, 3), (4, np.sqrt(12))])
def test_beams_on_one_channel_are_as_far_apart_as_the_reuse_factor_allows(reuse_factor, spacing):
    """In a hexagonal pattern with outer radius R and reuse factor N the distance is sqrt(3 N) R."""
    grid = hexagonal_beams(32, HEIGHT_m, 20, -115, reuse_factor)
    np.testing.assert_allclose(spacing_in_beam_radii(grid), spacing, rtol=1e-9)
    assert len(np.unique(grid.channel)) == reuse_factor


@pytest.mark.parametrize("tx_gain_dBi", [25, 32, 38.5])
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


def test_missing_neighbours_are_marked():
    grid = hexagonal_beams(6, HEIGHT_m, 20, -115, 3)
    assert grid.num_elements_u == 1
    assert 1 < grid.num_beams < 15
    num_on_same_channel = np.sum(grid.channel[:, None] == grid.channel, axis=1)
    np.testing.assert_array_equal(
        np.sum(grid.co_channel_neighbours != NO_BEAM, axis=1), num_on_same_channel - 1
    )


def test_beams_beyond_the_horizon_have_a_finite_power():
    """At a low minimum elevation the outermost beam centres miss the Earth."""
    grid = hexagonal_beams(31, HEIGHT_m, 5, -115, 3)
    sin_horizon = 6371 / 7371
    assert np.hypot(grid.u_center, grid.v_center).max() > sin_horizon
    assert np.all(np.isfinite(grid.EIRP_density_dBm_Hz))


def test_oneweb_beams_touch_at_their_half_power_points():
    grid = oneweb_beams()
    np.testing.assert_allclose(np.diff(grid.v_center), 2 * half_power_radius(32), rtol=1e-12)
    np.testing.assert_array_equal(grid.v_center, -grid.v_center[::-1])
