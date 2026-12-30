"""Link geometry: the formulas agree with each other and with cases that are known in closed form."""

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_MEAN_m
from walkersim.link.geometry import (
    beam_footprint_semi_axes_m,
    coverage_area_m2,
    coverage_radius_m,
    earth_central_angle_deg,
    nadir_angle_deg,
    slant_range_in_direction_m,
    slant_range_m,
    slant_range_to_ground_distance_m,
    spreading_loss_dB_m2,
)

HEIGHTS_m = np.array([500e3, 1200e3, 8000e3])
ELEVATIONS_deg = np.array([[0.1], [20], [45], [89]])


@pytest.mark.parametrize("earth_radius_m", [EARTH_RADIUS_MEAN_m, EARTH_RADIUS_EQUATOR_m])
def test_three_ways_to_the_slant_range_agree(earth_radius_m):
    """From the elevation at the UE, the nadir angle at the satellite, and the distance on the ground."""
    from_elevation_m = slant_range_m(HEIGHTS_m, ELEVATIONS_deg, earth_radius_m)
    sin_nadir_angle = np.sin(np.radians(nadir_angle_deg(HEIGHTS_m, ELEVATIONS_deg, earth_radius_m)))
    ground_distance_m = coverage_radius_m(HEIGHTS_m, ELEVATIONS_deg, earth_radius_m)
    np.testing.assert_allclose(
        slant_range_in_direction_m(HEIGHTS_m, sin_nadir_angle, earth_radius_m), from_elevation_m, rtol=1e-9
    )
    np.testing.assert_allclose(
        slant_range_to_ground_distance_m(HEIGHTS_m, ground_distance_m, earth_radius_m),
        from_elevation_m,
        rtol=1e-9,
    )


def test_a_satellite_overhead_is_its_height_away():
    np.testing.assert_allclose(slant_range_m(HEIGHTS_m, 90), HEIGHTS_m, rtol=1e-9)
    np.testing.assert_allclose(nadir_angle_deg(HEIGHTS_m, 90), 0, atol=1e-9)
    np.testing.assert_allclose(earth_central_angle_deg(HEIGHTS_m, 90), 0, atol=1e-9)


def test_a_direction_that_misses_the_earth_gets_the_distance_to_the_horizon():
    orbit_height_m = 1000e3
    horizon_m = slant_range_m(orbit_height_m, 0)
    sin_horizon = EARTH_RADIUS_MEAN_m / (EARTH_RADIUS_MEAN_m + orbit_height_m)
    beyond = [sin_horizon + 0.01, 0.99, 1.2]
    np.testing.assert_allclose(slant_range_in_direction_m(orbit_height_m, beyond), horizon_m, rtol=1e-6)


def test_a_small_footprint_is_nearly_a_flat_circle():
    radius_m = coverage_radius_m(500e3, 80)
    np.testing.assert_allclose(coverage_area_m2(500e3, 80), np.pi * radius_m**2, rtol=1e-4)


def test_a_very_high_satellite_covers_almost_half_the_earth():
    half_earth_m2 = 2 * np.pi * EARTH_RADIUS_MEAN_m**2
    np.testing.assert_allclose(coverage_area_m2(1e13, 0), half_earth_m2, rtol=1e-5)


def test_beam_footprint_is_round_below_the_satellite_and_stretched_at_30_degrees():
    semi_major_m, semi_minor_m = beam_footprint_semi_axes_m(2, 1000e3, np.array([90, 30]))
    # 1 degree to each side at 1000 km
    np.testing.assert_allclose(semi_minor_m[0], 1000e3 * np.pi / 180, rtol=1e-9)
    np.testing.assert_allclose(semi_major_m / semi_minor_m, [1, 2], rtol=1e-12)


def test_spreading_loss_grows_by_20_dB_per_decade():
    np.testing.assert_allclose(spreading_loss_dB_m2([1, 10]), 10 * np.log10(4 * np.pi) + [0, 20], rtol=1e-12)
