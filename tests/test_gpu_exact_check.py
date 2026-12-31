"""The exact check with its points evaluated on an OpenCL device: the same numbers, to the last bit.

The tests that need a device run on each one this machine has. An OpenCL driver for the processor (PoCL) will
do.
"""

from pathlib import Path

import numpy as np
import pytest

from tests.test_gpu import on_every_device
from walkersim import gpu
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.device_waves import DeviceWaves
from walkersim.exact_coverage.exact_check import longitudes_to_search
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point
from walkersim.propagation import walker_delta_orbits
from walkersim.synthesis.candidates import CANDIDATE_DTYPE, candidate_grid, design_of, zone_of
from walkersim.synthesis.sweep_files import read_sweep

SWEEPS = Path(__file__).parents[1] / "data/sweeps"


def random_wave(seed: int, num_points: int) -> tuple[list[Pattern], np.ndarray, np.ndarray]:
    """Return constellations between 200 and 36 000 km, and points anywhere under any of them."""
    random = np.random.default_rng(seed)
    patterns = [
        Pattern(
            walker_delta_orbits(
                np.exp(random.uniform(np.log(200e3), np.log(36_000e3))),
                random.uniform(0, 180),
                *random.integers(1, 15, 2).tolist(),
                0,
            ),
            np.eye(3),
        )
        for _ in range(20)
    ]
    points = random.uniform([-np.pi / 2, -4, 0], [np.pi / 2, 4, 6], (num_points, 3))
    return patterns, points, random.integers(len(patterns), size=num_points).astype(np.int32)


def on_the_processor(patterns: list[Pattern], points: np.ndarray, pattern_of_point: np.ndarray) -> np.ndarray:
    sines = np.empty(len(points))
    for number, pattern in enumerate(patterns):
        sines[pattern_of_point == number] = pattern.highest_satellite(points[pattern_of_point == number])
    return sines


@on_every_device
@pytest.mark.parametrize("seed", range(5))
def test_every_sine_equals_that_of_the_processor(device: str, seed: int) -> None:
    wave = random_wave(seed, 50_000)
    computed = DeviceWaves(device, num_threads=2).highest_satellites(*wave)
    np.testing.assert_array_equal(computed, on_the_processor(*wave))


@on_every_device
def test_the_device_leaves_ties_to_the_processor_and_little_else(device: str) -> None:
    """Over the equator at the phase 0, two planes of a constellation are often equally far away."""
    pattern = Pattern(walker_delta_orbits(700e3, 60.0, 8, 9, 0), np.eye(3))
    half_way = np.pi / 8 * (2 * np.arange(8) + 1)
    ties = np.stack([np.zeros(8), half_way, np.zeros(8)], axis=1)
    waves = DeviceWaves(device)
    undecided = gpu._gpu.UNDECIDED_SATELLITE
    assert (waves.satellites_named([pattern], ties, np.zeros(8, dtype=np.int32)) == undecided).all()

    patterns, points, pattern_of_point = random_wave(7, 100_000)
    named = waves.satellites_named(patterns, points, pattern_of_point)
    assert (named == undecided).mean() < 0.01


@on_every_device
@pytest.mark.parametrize("sweep_name", ["regional_delta", "star"])
def test_the_stored_designs_and_smaller_ones_get_the_same_verdict(device: str, sweep_name: str) -> None:
    """Every design of the stored sweep, with its margin, and at every tenth orbit height 20 designs of the
    grid that are a little smaller and have a gap."""
    waves = DeviceWaves(device)
    stored = read_sweep(SWEEPS / sweep_name)
    zone, grid = zone_of(stored.config), candidate_grid(stored.config)
    random = np.random.default_rng(0)
    for number, altitude in enumerate(stored.altitudes):
        orbit_height_m = altitude.orbit_height_km * 1e3
        covering = [{name: getattr(p, name) for name in CANDIDATE_DTYPE.names} for p in altitude.passing]
        num_sats = altitude.selected.num_sats
        smaller = grid[(grid["num_sats"] < num_sats) & (grid["num_sats"] > 0.8 * num_sats)]
        rejected = random.choice(smaller, 20) if number % 10 == 0 else []
        for candidate in [*covering, *rejected]:
            design = design_of(stored.config, orbit_height_m, candidate)
            pattern = Pattern(design.orbits(zone), zone.inertial_to_earth)
            problem = (
                margin_geometry(design.orbit_radius_m, zone.min_elevation_deg, zone.latitude_range_deg),
                tuple(np.radians(zone.latitude_range_deg)),
                longitudes_to_search(design, zone),
                (0.0, 2 * np.pi / design.sats_per_plane),
            )
            options = dict(tolerance=np.radians(1e-2), stop_at_gap=True)
            on_device = find_worst_point(waves.pattern(pattern), *problem, **options)
            assert on_device == find_worst_point(pattern, *problem, **options)
            assert (on_device.lower_bound >= 0) == isinstance(candidate, dict)


@pytest.mark.parametrize("orbit_height_m", [200e3, 1000e3, 20_000e3])
def test_a_sine_in_single_precision_stays_within_the_bound(orbit_height_m: float) -> None:
    """The formula of highest_satellite.cl with every operation in one number type, against the bound that
    single_precision.hpp derives. The errors seen are smaller, because roundings rarely all go the same way;
    they must still be large enough to need the bound."""
    random = np.random.default_rng(0)
    count = 300_000
    now = random.normal(size=(3, count))
    now /= np.linalg.norm(now, axis=0)
    later = np.cross(now, random.normal(size=(3, count)), axis=0)
    later /= np.linalg.norm(later, axis=0)
    phase = random.uniform(0, 7, count)
    point_distance = EARTH_RADIUS_EQUATOR_m / (EARTH_RADIUS_EQUATOR_m + orbit_height_m)
    # Most points nearly below the satellite, where the range is shortest and the error largest.
    up = np.cos(phase) * now + np.sin(phase) * later + 0.1 * random.normal(size=(3, count))
    up /= np.linalg.norm(up, axis=0)

    def sine(number_type) -> np.ndarray:
        cosine, sine_ = np.cos(phase).astype(number_type), np.sin(phase).astype(number_type)
        point = (point_distance * up).astype(number_type)
        sight = cosine * now.astype(number_type) + sine_ * later.astype(number_type) - point
        vertical = up.astype(number_type)
        height = sight[0] * vertical[0] + sight[1] * vertical[1] + sight[2] * vertical[2]
        return height / np.sqrt(sight[0] * sight[0] + sight[1] * sight[1] + sight[2] * sight[2])

    error = np.abs(sine(np.float32) - sine(np.float64)).max()
    bound = 17 * 2.0**-24 * (1 + 1 / (1 - point_distance))
    assert 0.02 * bound < error < bound
