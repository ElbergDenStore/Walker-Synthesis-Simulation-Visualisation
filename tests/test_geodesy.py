"""Geodetic coordinates: C++ against the NumPy twin, and both against ERFA."""

from types import ModuleType

import erfa
import numpy as np
import pytest

from walkersim import geodesy
from walkersim.reference import geodesy as twin

WGS84 = 1
TOLERANCE_m = 1e-6
BOTH_VERSIONS = pytest.mark.parametrize("module", [geodesy, twin], ids=["C++ kernel", "numpy twin"])


@pytest.fixture
def coordinates() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Latitude, longitude (degrees) and height (m): random points, then the poles, equator and date line."""
    random = np.random.default_rng(1)
    latitude = np.concatenate([random.uniform(-90, 90, 2000), [90, -90, 0, 0, 89.9999999]])
    longitude = np.concatenate([random.uniform(-180, 180, 2000), [0, 0, 180, 0, 12]])
    height = np.concatenate([random.uniform(-5e3, 2e6, 1000), random.uniform(2e6, 4e7, 1000), np.zeros(5)])
    return latitude, longitude, height


def largest_error_m(computed: tuple, expected: tuple) -> float:
    """Compare two (latitude, longitude, height), with the angles turned into metres at that height."""
    latitude, longitude, height_m = (np.abs(a - b) for a, b in zip(computed, expected, strict=True))
    radius_m = 6378137 + expected[2]
    to_the_east_m = np.deg2rad(longitude) * radius_m * np.cos(np.deg2rad(expected[0]))
    return max((np.deg2rad(latitude) * radius_m).max(), to_the_east_m.max(), height_m.max())


@BOTH_VERSIONS
def test_positions_match_erfa(module: ModuleType, coordinates: tuple) -> None:
    latitude, longitude, height_m = coordinates
    expected_m = erfa.gd2gc(WGS84, np.deg2rad(longitude), np.deg2rad(latitude), height_m)
    assert np.abs(module.geodetic_to_ecef(*coordinates) - expected_m).max() < TOLERANCE_m


@BOTH_VERSIONS
def test_coordinates_of_an_erfa_position_are_the_ones_it_was_made_from(
    module: ModuleType, coordinates: tuple
) -> None:
    """ERFA's own inverse is no reference at orbit height: its latitude is off by up to 1 mm there."""
    latitude, longitude, height_m = coordinates
    positions_m = erfa.gd2gc(WGS84, np.deg2rad(longitude), np.deg2rad(latitude), height_m)
    assert largest_error_m(module.ecef_to_geodetic(positions_m), coordinates) < TOLERANCE_m


@BOTH_VERSIONS
def test_coordinates_match_erfa_near_the_ground(module: ModuleType, coordinates: tuple) -> None:
    latitude, longitude, height_m = coordinates
    near_ground_m = height_m / 1000
    positions_m = erfa.gd2gc(WGS84, np.deg2rad(longitude), np.deg2rad(latitude), near_ground_m)[:1000]
    expected_longitude, expected_latitude, expected_height_m = erfa.gc2gd(WGS84, positions_m)
    expected = (np.rad2deg(expected_latitude), np.rad2deg(expected_longitude), expected_height_m)
    assert largest_error_m(module.ecef_to_geodetic(positions_m), expected) < TOLERANCE_m


def test_kernel_equals_twin(coordinates: tuple) -> None:
    positions_m = twin.geodetic_to_ecef(*coordinates)
    radius_m = np.linalg.norm(positions_m, axis=-1, keepdims=True)
    assert (np.abs(geodesy.geodetic_to_ecef(*coordinates) - positions_m) / radius_m).max() < 1e-12

    kernel_latitude, kernel_longitude, kernel_height_m = geodesy.ecef_to_geodetic(positions_m)
    twin_latitude, twin_longitude, twin_height_m = twin.ecef_to_geodetic(positions_m)
    np.testing.assert_allclose(kernel_latitude, twin_latitude, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(kernel_longitude, twin_longitude, rtol=1e-12, atol=1e-12)
    assert (np.abs(kernel_height_m - twin_height_m) / radius_m[:, 0]).max() < 1e-12


def test_any_shape_of_points_is_accepted() -> None:
    positions_m = geodesy.geodetic_to_ecef(np.zeros((4, 5)), np.arange(5.0))
    assert positions_m.shape == (4, 5, 3)
    assert geodesy.ecef_to_geodetic(positions_m)[2].shape == (4, 5)
