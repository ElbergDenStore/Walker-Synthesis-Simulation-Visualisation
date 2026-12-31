"""The margin and its rates: the elevation rule, and a bound that random motions never exceed."""

import numpy as np
import pytest

from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.propagation import walker_delta_orbits

ZONE_deg = (54.6, 83.7)


def test_the_margin_is_zero_at_the_minimum_elevation_and_falls_with_the_satellite():
    geometry = MarginGeometry(7378e3, 20.0, ZONE_deg)
    margin = geometry.margin(np.sin(np.radians([10.0, 19.9, 20.0, 20.1, 90.0])))
    assert margin[2] == pytest.approx(0, abs=1e-12)
    assert np.all(np.diff(margin) > 0)


def test_overhead_the_margin_is_the_radius_of_the_footprint():
    # On a sphere: arccos(R / r cos e) - e, with the radius of the pole for a zone that is only the pole.
    geometry = MarginGeometry(7378e3, 20.0, (89.999, 90.0))
    footprint = np.arccos(6356.752e3 / 7378e3 * np.cos(np.radians(20))) - np.radians(20)
    assert geometry.margin(np.array(1.0)) == pytest.approx(footprint, rel=1e-6)


@pytest.mark.parametrize("orbit_height_m", [500e3, 1200e3])
def test_the_rates_are_just_above_those_of_a_sphere(orbit_height_m):
    geometry = MarginGeometry(6378.137e3 + orbit_height_m, 20.0, ZONE_deg)
    for rate in (geometry.rate_per_ground_angle, geometry.rate_per_orbit_angle):
        assert 1 < rate < 1.03


def test_below_the_horizon_the_margin_goes_on_to_the_other_side_of_the_earth():
    geometry = MarginGeometry(7378e3, 0.0, ZONE_deg)
    margin = geometry.margin(np.sin(np.radians([-90.0, -30.0, -0.1, 0.0])))
    assert np.all(np.diff(margin) > 0) and margin[2] < 0
    assert margin[0] == geometry.lowest_margin == pytest.approx(geometry.margin(np.array(1.0)) - np.pi)


@pytest.mark.parametrize("latitude_range_deg", [ZONE_deg, (-10.0, 40.0)])
@pytest.mark.parametrize("architecture", [(8, 12, 3), (1, 1, 0)], ids=["many", "one below the horizon"])
def test_no_random_motion_changes_the_margin_faster_than_the_bound(latitude_range_deg, architecture):
    pattern = Pattern(walker_delta_orbits(700e3, 60.0, *architecture), np.eye(3))
    geometry = MarginGeometry(pattern.orbit_radius_m, 20.0, latitude_range_deg)
    random = np.random.default_rng(0)
    south, north = np.radians(latitude_range_deg)
    start = random.uniform([south, 0, 0], [north, 2 * np.pi, 1], (20_000, 3))
    end = start + random.uniform(-1, 1, start.shape) * random.choice([1e-4, 1e-2], (len(start), 1))
    end[:, 0] = np.clip(end[:, 0], south, north)

    change = np.abs(
        geometry.margin(pattern.highest_satellite(end)) - geometry.margin(pattern.highest_satellite(start))
    )
    nearest_equator = np.where(
        start[:, 0] * end[:, 0] < 0, 0, np.minimum(np.abs(start[:, 0]), np.abs(end[:, 0]))
    )
    moved = np.abs(end - start)
    ground_angle = np.hypot(moved[:, 0], np.cos(nearest_equator) * moved[:, 1])
    bound = geometry.rate_per_ground_angle * ground_angle + geometry.rate_per_orbit_angle * moved[:, 2]
    assert np.all(change <= bound + 1e-12)
    assert np.max(change / bound) > 0.95  # the bound is not loose either
