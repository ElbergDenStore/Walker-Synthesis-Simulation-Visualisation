"""The margin and its rates: the elevation rule, and a bound that random motions never exceed."""

import re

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
@pytest.mark.parametrize(
    ("architecture", "rank"),
    [((1, 1, 0), 1), *((which, rank) for which in ((8, 12, 3), (1, 4, 0)) for rank in (1, 2, 4))],
)
def test_no_random_motion_changes_the_margin_faster_than_the_bound(latitude_range_deg, architecture, rank):
    """The satellite of a rank is often another one after the motion."""
    pattern = Pattern(walker_delta_orbits(700e3, 60.0, *architecture), np.eye(3))
    geometry = MarginGeometry(pattern.orbit_radius_m, 20.0, latitude_range_deg)
    random = np.random.default_rng(0)
    south, north = np.radians(latitude_range_deg)
    start = random.uniform([south, 0, 0], [north, 2 * np.pi, 1], (20_000, 3))
    end = start + random.uniform(-1, 1, start.shape) * random.choice([1e-4, 1e-2], (len(start), 1))
    end[:, 0] = np.clip(end[:, 0], south, north)

    change = np.abs(
        geometry.margin(pattern.highest_satellite(end, rank))
        - geometry.margin(pattern.highest_satellite(start, rank))
    )
    nearest_equator = np.where(
        start[:, 0] * end[:, 0] < 0, 0, np.minimum(np.abs(start[:, 0]), np.abs(end[:, 0]))
    )
    moved = np.abs(end - start)
    ground_angle = np.hypot(moved[:, 0], np.cos(nearest_equator) * moved[:, 1])
    bound = geometry.rate_per_ground_angle * ground_angle + geometry.rate_per_orbit_angle * moved[:, 2]
    assert np.all(change <= bound + 1e-12)
    assert np.max(change / bound) > 0.95  # the bound is not loose either


def ground(latitude, longitude):
    """Return points on WGS84 in metres and their verticals, `[point, xyz]`, from the textbook formulas."""
    e2 = 0.0066943799901413165
    normal_radius_m = 6378137.0 / np.sqrt(1 - e2 * np.sin(latitude) ** 2)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    return normal_radius_m[:, None] * up * [1, 1, 1 - e2], up


def elevation_of(latitude, longitude, satellite_m):
    """Return the elevation of one satellite per point, in radians."""
    point_m, up = ground(latitude, longitude)
    sight_m = satellite_m - point_m
    return np.arcsin(np.clip(np.sum(sight_m * up, axis=1) / np.linalg.norm(sight_m, axis=1), -1, 1))


def random_directions(random, count):
    vectors = random.normal(size=(count, 3))
    return vectors / np.linalg.norm(vectors, axis=1)[:, None]


@pytest.mark.parametrize("orbit_height_m", [5e3, 150e3, 500e3, 1200e3, 8000e3, 35786e3])
@pytest.mark.parametrize(
    "latitude_range_deg", [ZONE_deg, (-10.0, 10.0), (45.0, 45.5), (30.0, 60.0), (83.0, 90.0), (-90.0, 90.0)]
)
def test_no_satellite_in_any_direction_breaks_the_bound(orbit_height_m, latitude_range_deg):
    """The point and the satellite move separately and together, at elevations from -90 to 90 degrees."""
    count, step = 30_000, 1e-4
    orbit_radius_m = 6378137.0 + orbit_height_m
    geometry = MarginGeometry(orbit_radius_m, 20.0, latitude_range_deg)
    random = np.random.default_rng(1)
    south, north = np.radians(latitude_range_deg)
    latitude, longitude = random.uniform(south, north - step, count), random.uniform(0, 2 * np.pi, count)
    satellite = random_directions(random, count)
    # Half of the satellites near the zenith or the opposite point, where random ones hardly ever are.
    point_m, up = ground(latitude, longitude)
    overhead_m = point_m + orbit_height_m * up
    spread_m = random.choice([1, 1e3, 1e5], (count, 1)) * random_directions(random, count)
    near = (overhead_m + spread_m) * random.choice([-1, 1], (count, 1))
    satellite[::2] = (near / np.linalg.norm(near, axis=1)[:, None])[::2]

    sideways = np.cross(satellite, random_directions(random, count))
    sideways /= np.linalg.norm(sideways, axis=1)[:, None]
    moved_satellite = np.cos(step) * satellite + np.sin(step) * sideways
    heading = random.uniform(0, np.pi, count)  # northwards or level, so that the point stays in the zone
    moved_latitude = latitude + step * np.sin(heading)
    # An upper limit of the way along the parallel is taken where the parallel is longest.
    widest = np.cos(
        np.where(latitude * moved_latitude < 0, 0, np.minimum(abs(latitude), abs(moved_latitude)))
    )
    moved_longitude = longitude + step * np.cos(heading) / np.maximum(widest, 1e-9)

    def margin(latitude, longitude, satellite):
        elevation = elevation_of(latitude, longitude, orbit_radius_m * satellite)
        return elevation, geometry.margin(np.sin(elevation))

    elevation, before = margin(latitude, longitude, satellite)
    assert np.degrees(elevation.min()) < -89 and np.degrees(elevation.max()) > 89
    by_point, by_satellite = geometry.rate_per_ground_angle * step, geometry.rate_per_orbit_angle * step
    for after, bound in (
        (margin(moved_latitude, moved_longitude, satellite)[1], by_point),
        (margin(latitude, longitude, moved_satellite)[1], by_satellite),
        (margin(moved_latitude, moved_longitude, moved_satellite)[1], by_point + by_satellite),
    ):
        # Near the zenith the sine loses half of the digits of the elevation: 1e-8 of the 1e-4 moved here.
        assert np.abs(after - before).max() <= bound * (1 + 1e-6)


def test_the_message_about_other_latitudes_names_the_angles_that_were_given() -> None:
    geometry = MarginGeometry(7e6, 20, (0, 60))
    with pytest.raises(ValueError, match=re.escape("[0.0, 70.0] degrees, are not all among")) as refused:
        geometry.require_match(7e6, (0.0, float(np.radians(70))))
    assert "[0.0, 60.0] degrees" in str(refused.value)
