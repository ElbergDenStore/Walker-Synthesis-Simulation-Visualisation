"""The highest satellite above a point: the kernel of the exact check against its readable twin, and one place
under many inclinations against the simulation."""

from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim import _core
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.coverage import simulate_service
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.propagation import earth_frame_at, kepler_propagator, walker_delta_orbits
from walkersim.reference.highest_satellite import highest_satellite

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)


def unit_vectors(random: np.random.Generator, num_sats: int) -> tuple[np.ndarray, np.ndarray]:
    """Return random circular orbits as the two arrays `[xyz, satellite]` that the kernel takes."""
    now = random.normal(size=(3, num_sats))
    now /= np.linalg.norm(now, axis=0)
    later = np.cross(now, random.normal(size=(3, num_sats)), axis=0)
    return now, later / np.linalg.norm(later, axis=0)


@pytest.mark.parametrize("rank", [1, 2, 3, 4, _core.LARGEST_RANK])
@pytest.mark.parametrize("num_sats", [1, 2, 31, 32, 33, 100, 1000])
@pytest.mark.parametrize("orbit_height_m", [300e3, 1000e3, 36_000e3])
def test_the_kernel_equals_the_twin(num_sats: int, orbit_height_m: float, rank: int) -> None:
    random = np.random.default_rng(num_sats)
    radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m
    now, later = unit_vectors(random, num_sats)
    points = random.uniform([-np.pi / 2, -4, -4], [np.pi / 2, 4, 4], (500, 3))
    computed = _core.highest_satellite(radius_m, now, later, points, rank)
    # The kernel takes the squared range as a difference of squares as large as (radius + Earth's radius)^2.
    # Their rounding is what separates the two, and it counts most where the range is smallest.
    distance_ratio = (radius_m + EARTH_RADIUS_EQUATOR_m) / orbit_height_m
    tolerance = 1e-12 + 8 * np.finfo(float).eps * distance_ratio**2
    np.testing.assert_allclose(
        computed, highest_satellite(radius_m, now, later, points, rank), atol=tolerance
    )


def test_without_a_rank_it_is_the_highest() -> None:
    now, later = unit_vectors(np.random.default_rng(0), 56)
    points = np.random.default_rng(1).uniform(-1.5, 1.5, (1000, 3))
    np.testing.assert_array_equal(
        _core.highest_satellite(8e6, now, later, points), _core.highest_satellite(8e6, now, later, points, 1)
    )


@pytest.mark.parametrize("kernel", [_core.highest_satellite, highest_satellite])
def test_satellites_at_one_place_each_count_and_missing_ones_stand_straight_below(kernel) -> None:
    now, later = unit_vectors(np.random.default_rng(3), 40)
    twice = np.concatenate([now, now], axis=1), np.concatenate([later, later], axis=1)
    points = np.random.default_rng(4).uniform(-1.5, 1.5, (200, 3))
    for rank in (1, 2, 3):
        alone = kernel(8e6, now, later, points, rank)
        np.testing.assert_array_equal(kernel(8e6, *twice, points, 2 * rank - 1), alone)
        np.testing.assert_array_equal(kernel(8e6, *twice, points, 2 * rank), alone)
    np.testing.assert_array_equal(kernel(8e6, now[:, :3], later[:, :3], points, 4), -1.0)


@pytest.mark.parametrize("rank", [-1, 0, _core.LARGEST_RANK + 1])
def test_a_rank_that_does_not_exist_is_refused(rank: int) -> None:
    now, later = unit_vectors(np.random.default_rng(0), 4)
    with pytest.raises(ValueError, match="rank must be"):
        _core.highest_satellite(8e6, now, later, np.zeros((1, 3)), rank)


def test_the_kernel_takes_a_satellite_straight_above_and_straight_below() -> None:
    now, later = np.array([[1.0], [0.0], [0.0]]), np.array([[0.0], [1.0], [0.0]])
    points = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, np.pi], [0.0, 1.0, 1.0]])
    np.testing.assert_allclose(_core.highest_satellite(8e6, now, later, points), [1, -1, 1], atol=1e-12)


@pytest.mark.parametrize("rank", [1, 3])
@pytest.mark.parametrize("place", [0, 40, 99])
def test_one_satellite_that_is_not_a_number_is_not_passed_over(place: int, rank: int) -> None:
    now, later = unit_vectors(np.random.default_rng(0), 100)
    later[1, place] = np.nan
    assert np.isnan(_core.highest_satellite(8e6, now, later, np.zeros((3, 3)) + 0.3, rank)).all()


def test_the_kernel_refuses_arrays_of_another_shape() -> None:
    now, later = unit_vectors(np.random.default_rng(0), 4)
    with pytest.raises(ValueError, match="must both be"):
        _core.highest_satellite(8e6, now, later[:, :3], np.zeros((1, 3)))
    with pytest.raises(ValueError, match="points must be"):
        _core.highest_satellite(8e6, now, later, np.zeros((3, 1)))


def test_a_pattern_and_the_simulation_agree() -> None:
    """The exact check and the simulation place satellites with separate code."""
    orbits = walker_delta_orbits(800e3, 63.0, 5, 7, 3)
    pattern = Pattern(orbits, np.eye(3))
    latitude_deg, longitude_deg = np.array([-33.0, 0.0, 70.0]), np.array([10.0, 200.0, 333.0])
    frame = _core.UniformRotation(0.0, 0.0)  # an Earth at rest, so that both use the same axes
    service = simulate_service(_core.KeplerCpu(orbits, frame), latitude_deg, longitude_deg, [0.0], -90.0)
    points = np.stack([np.radians(latitude_deg), np.radians(longitude_deg), np.zeros(3)], axis=1)
    # The simulation reports the nearest satellite. On a sphere it is the highest, and here too.
    np.testing.assert_allclose(
        np.degrees(np.arcsin(pattern.highest_satellite(points))), service.elevation_deg[:, 0], atol=1e-9
    )


def test_one_place_under_many_inclinations_equals_a_simulation_of_each() -> None:
    inclinations_deg = np.array([0.0, 44.0, 70.5, 71.0, 90.0, 110.0])
    place = (61.0, -20.0)
    seconds = 4321.0
    best_deg = _core.best_elevations_deg(
        walker_delta_orbits(1000e3, 12.0, 4, 14, 2),
        np.radians(inclinations_deg),
        earth_frame_at(EPOCH, "equator_of_date"),
        *place,
        seconds,
    )
    for inclination_deg, found_deg in zip(inclinations_deg, best_deg, strict=True):
        propagator = kepler_propagator(walker_delta_orbits(1000e3, inclination_deg, 4, 14, 2), EPOCH)
        problem = (propagator, np.array([place[0]]), np.array([place[1]]), np.array([seconds]), -90.0)
        assert found_deg == pytest.approx(simulate_service(*problem).elevation_deg[0, 0], abs=1e-9)


@pytest.mark.parametrize("rank", [1, 2, 3, 5])
def test_the_simulation_counts_a_satellite_more_just_below_the_elevation_of_each_rank(rank: int) -> None:
    """So the elevation that one place gives for a rank is the one that the counting of the simulation
    uses."""
    inclinations_deg = np.array([50.0, 70.5, 90.0])
    problem = (np.array([61.0]), np.array([-20.0]), np.array([4321.0]))
    of_rank_deg = _core.best_elevations_deg(
        walker_delta_orbits(1000e3, 12.0, 4, 14, 2),
        np.radians(inclinations_deg),
        earth_frame_at(EPOCH, "equator_of_date"),
        *(float(value[0]) for value in problem),
        rank,
    )
    for inclination_deg, elevation_deg in zip(inclinations_deg, of_rank_deg, strict=True):
        propagator = kepler_propagator(walker_delta_orbits(1000e3, inclination_deg, 4, 14, 2), EPOCH)
        below, above = (
            simulate_service(propagator, *problem, elevation_deg + shift_deg).num_visible[0, 0]
            for shift_deg in (-1e-9, 1e-9)
        )
        assert (below, above) == (rank, rank - 1)


def test_one_place_has_no_satellite_of_a_rank_above_their_number() -> None:
    three = walker_delta_orbits(1000e3, 60.0, 1, 3, 0)
    frame = earth_frame_at(EPOCH, "equator_of_date")
    assert _core.best_elevations_deg(three, np.array([1.0]), frame, 10.0, 20.0, 0.0, 4) == [-90.0]
