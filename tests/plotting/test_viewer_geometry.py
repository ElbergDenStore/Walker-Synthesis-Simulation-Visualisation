"""The shapes the 3D viewer draws. Nothing here needs a graphics driver."""

import dataclasses

import numpy as np
import pytest

from walkersim.config import SimulationConfig, load_preset
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.geodesy import ecef_to_geodetic
from walkersim.geometry.satellite_view import earth_central_angle_deg
from walkersim.plotting.viewer_geometry import (
    MOST_ORBITS,
    ConstellationMotion,
    footprint_outlines,
    latitude_circle,
    orbits_to_draw,
)
from walkersim.propagation import EARTH_FRAMES, kepler_propagator, walker_delta_orbits
from walkersim.simulate import propagator_from_config

PRESETS = ("default_walker_delta", "default_walker_star")
TIME_s = 1234.0


def simulation(preset: str, **changes) -> SimulationConfig:
    return dataclasses.replace(load_preset(preset), **changes)


def angle_deg(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(first, axis=-1) * np.linalg.norm(second, axis=-1)
    return np.degrees(np.arccos(np.sum(first * second, axis=-1) / lengths))


@pytest.mark.parametrize("preset", PRESETS)
def test_satellites_and_rings_lie_at_the_orbit_radius(preset: str) -> None:
    config = simulation(preset)
    motion = ConstellationMotion(config)
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + 1_000_000
    satellites_m = motion.satellites(TIME_s)
    rings_m = motion.orbit_rings(TIME_s)

    assert satellites_m.shape == (config.constellation.num_sats, 3)
    assert rings_m.shape[0] == config.constellation.num_planes
    np.testing.assert_allclose(np.linalg.norm(satellites_m, axis=-1), orbit_radius_m, rtol=1e-12)
    np.testing.assert_allclose(np.linalg.norm(rings_m, axis=-1), orbit_radius_m, rtol=1e-12)


@pytest.mark.parametrize("preset", PRESETS)
@pytest.mark.parametrize("earth_frame", EARTH_FRAMES)
def test_each_ring_is_a_closed_circle_through_the_satellites_of_its_plane(
    preset: str, earth_frame: str
) -> None:
    config = simulation(preset, earth_frame=earth_frame)
    motion = ConstellationMotion(config)
    satellites_m = motion.satellites(TIME_s).reshape(config.constellation.num_planes, -1, 3)

    for ring_m, plane_satellites_m in zip(motion.orbit_rings(TIME_s), satellites_m, strict=True):
        np.testing.assert_allclose(ring_m[0], ring_m[-1], atol=1e-2)
        np.testing.assert_allclose(ring_m[0], plane_satellites_m[0], atol=1e-6)
        normal = np.cross(ring_m[0], ring_m[len(ring_m) // 4])
        normal /= np.linalg.norm(normal)
        np.testing.assert_allclose(ring_m @ normal, 0, atol=1e-2)
        np.testing.assert_allclose(plane_satellites_m @ normal, 0, atol=1e-2)


@pytest.mark.parametrize("seam_latitude_deg", [None, 0.0])
def test_the_viewer_draws_the_satellites_that_are_simulated(seam_latitude_deg: float | None) -> None:
    config = simulation("default_walker_star")
    constellation = dataclasses.replace(config.constellation, seam_latitude_deg=seam_latitude_deg)
    config = dataclasses.replace(config, constellation=constellation)
    simulated_m = propagator_from_config(config).positions_ecef(np.array([TIME_s]))[0]
    np.testing.assert_array_equal(ConstellationMotion(config).satellites(TIME_s), simulated_m)


def test_sgp4_rings_nearly_close() -> None:
    config = simulation("default_walker_delta", propagator="sgp4")
    rings_m = ConstellationMotion(config).orbit_rings(TIME_s)
    # The ring is one two-body period long. The flattened Earth changes the period and turns the plane a
    # little, so the end misses the start: by 23 km here, one pixel in an image of the whole globe.
    assert np.linalg.norm(rings_m[:, 0] - rings_m[:, -1], axis=-1).max() < 40e3


def test_the_planes_beside_the_seam_of_a_star_move_oppositely() -> None:
    config = simulation("default_walker_star")
    motion = ConstellationMotion(config)
    northward = motion.flight_directions(TIME_s)[:, 2].reshape(config.constellation.num_planes, -1)
    satellites_m = motion.satellites(TIME_s).reshape(config.constellation.num_planes, -1, 3)

    # On the side of the Earth where the first plane moves north, the last plane, half a turn on, moves south
    first_northbound = satellites_m[0, np.argmax(northward[0])]
    last_plane_nearest = np.argmin(angle_deg(satellites_m[-1], first_northbound))
    assert northward[0].max() > 0.9
    assert northward[-1, last_plane_nearest] < 0


@pytest.mark.parametrize("orbit_height_m", [500e3, 1000e3])
@pytest.mark.parametrize("min_elevation_deg", [0.0, 20.0, 40.0])
def test_footprint_on_a_sphere_has_the_closed_form_radius(
    orbit_height_m: float, min_elevation_deg: float
) -> None:
    directions = np.array([[1, 0, 0], [0, 0, 1], [0.6, 0, -0.8], [0.48, 0.64, 0.6]])
    satellites_m = (EARTH_RADIUS_EQUATOR_m + orbit_height_m) * directions
    outlines_m = footprint_outlines(satellites_m, min_elevation_deg, flattening=0)

    expected_deg = earth_central_angle_deg(orbit_height_m, min_elevation_deg, EARTH_RADIUS_EQUATOR_m)
    np.testing.assert_allclose(angle_deg(outlines_m, satellites_m[:, np.newaxis]), expected_deg, atol=1e-6)
    np.testing.assert_allclose(np.linalg.norm(outlines_m, axis=-1), EARTH_RADIUS_EQUATOR_m, rtol=1e-12)
    np.testing.assert_allclose(outlines_m[:, 0], outlines_m[:, -1], atol=1e-3)


def test_from_the_footprint_outline_the_simulation_sees_the_satellite_at_the_minimum_elevation() -> None:
    config = simulation("default_walker_delta")
    one_satellite = walker_delta_orbits(1000e3, 75.0, num_planes=1, sats_per_plane=1, phasing=0)
    propagator = kepler_propagator(one_satellite, config.start_time_utc)
    times_s = np.array([900.0])
    outline_m = footprint_outlines(propagator.positions_ecef(times_s)[0], min_elevation_deg=20.0)[0]
    latitude_deg, longitude_deg, height_m = ecef_to_geodetic(outline_m)

    service = simulate_service(propagator, latitude_deg, longitude_deg, times_s, min_elevation_deg=19.0)
    np.testing.assert_allclose(service.elevation_deg, 20.0, atol=1e-6)
    np.testing.assert_allclose(height_m, 0, atol=1e-3)


def test_latitude_circle() -> None:
    latitude_deg, _, height_m = ecef_to_geodetic(latitude_circle(54.6))
    np.testing.assert_allclose(latitude_deg, 54.6, atol=1e-9)
    np.testing.assert_allclose(height_m, 0, atol=1e-3)


def test_of_very_many_orbits_only_some_are_drawn_evenly_spread() -> None:
    assert list(orbits_to_draw(9)) == list(range(9))
    chosen = orbits_to_draw(241)
    assert len(set(chosen)) == MOST_ORBITS and chosen.max() < 241
    steps = np.diff(np.append(chosen, 241))
    assert steps.max() - steps.min() <= 1
