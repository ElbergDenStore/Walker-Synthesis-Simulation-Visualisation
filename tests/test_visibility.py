"""The visibility kernel in C++ against its NumPy twin, and the rules that both follow."""

import numpy as np
import pytest

from walkersim import _core
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.reference.visibility import service_history

FIELDS = ("num_visible", "serving_satellite", "slant_range_m", "elevation_deg", "azimuth_deg")


def kernel(satellites_m: np.ndarray, latitude_deg: float, longitude_deg: float, limit_deg: float) -> dict:
    """Return what one user sees of the satellites `[satellite, xyz]`, after checking the counting kernel."""
    count, *serving = _core.visible_satellites(satellites_m, latitude_deg, longitude_deg, limit_deg)
    assert count == serving[0]
    return dict(zip(FIELDS, serving, strict=True))


def twin(satellites_m: np.ndarray, latitude_deg: float, longitude_deg: float, limit_deg: float) -> dict:
    """Return the same from the twin."""
    history = service_history(
        satellites_m[None], np.array([latitude_deg]), np.array([longitude_deg]), limit_deg
    )
    return {field: getattr(history, field)[0, 0] for field in FIELDS}


BOTH_VERSIONS = pytest.mark.parametrize("sees", [kernel, twin], ids=["C++ kernel", "numpy twin"])


def random_satellites(random: np.random.Generator, count: int) -> np.ndarray:
    directions = random.normal(size=(count, 3))
    radius_m = random.uniform(6.6e6, 1.2e7, (count, 1))
    return directions / np.linalg.norm(directions, axis=1, keepdims=True) * radius_m


@pytest.mark.parametrize("min_elevation_deg", [-5.0, 0.0, 20.0, 60.0])
def test_kernel_equals_twin(min_elevation_deg: float) -> None:
    random = np.random.default_rng(1)
    num_with_service = 0
    for _ in range(500):
        user = (random.uniform(-90, 90), random.uniform(-180, 180))
        satellites_m = random_satellites(random, 60)
        computed = kernel(satellites_m, *user, min_elevation_deg)
        expected = twin(satellites_m, *user, min_elevation_deg)

        assert computed["num_visible"] == expected["num_visible"]
        assert computed["serving_satellite"] == expected["serving_satellite"]
        if expected["num_visible"] == 0:
            assert np.isnan([computed[field] for field in FIELDS[2:]]).all()
            continue
        num_with_service += 1
        assert computed["slant_range_m"] == pytest.approx(expected["slant_range_m"], rel=1e-12)

        # The line of sight may point 1e-12 rad elsewhere. Rounding explains 5e-14: positions of 1e7 m are
        # held to about 1e-9 m, and the nearest satellite is 2e5 m away. Towards the zenith the same error
        # becomes a larger angle: azimuth has no meaning there, and the arcsine is steep.
        tolerance_deg = np.rad2deg(1e-12) / np.cos(np.deg2rad(expected["elevation_deg"]))
        turn_deg = (computed["azimuth_deg"] - expected["azimuth_deg"] + 180) % 360 - 180
        assert abs(computed["elevation_deg"] - expected["elevation_deg"]) < tolerance_deg
        assert abs(turn_deg) < tolerance_deg
    assert num_with_service > 100


ABOVE_EQUATOR_m = np.array([EARTH_RADIUS_EQUATOR_m + 500e3, 0, 0])  # overhead for a user at 0 N, 0 E


@BOTH_VERSIONS
def test_a_satellite_exactly_at_the_limit_is_visible(sees) -> None:
    on_the_horizon_m = np.array([[EARTH_RADIUS_EQUATOR_m, 1e6, 0]])
    assert sees(on_the_horizon_m, 0, 0, 0.0)["num_visible"] == 1
    assert sees(on_the_horizon_m, 0, 0, 0.001)["num_visible"] == 0


@BOTH_VERSIONS
def test_the_nearest_visible_satellite_serves(sees) -> None:
    near_but_too_low_m = np.array([EARTH_RADIUS_EQUATOR_m + 10e3, 100e3, 0])
    far_overhead_m = 2 * ABOVE_EQUATOR_m
    near_and_slanted_m = ABOVE_EQUATOR_m + [0, 100e3, 0]
    seen = sees(np.array([near_but_too_low_m, far_overhead_m, near_and_slanted_m]), 0, 0, 20.0)
    assert seen["num_visible"] == 2
    assert seen["serving_satellite"] == 2
    assert seen["slant_range_m"] == pytest.approx(np.hypot(500e3, 100e3))


@BOTH_VERSIONS
def test_the_first_of_two_equally_near_satellites_serves(sees) -> None:
    seen = sees(np.array([2 * ABOVE_EQUATOR_m, ABOVE_EQUATOR_m, ABOVE_EQUATOR_m]), 0, 0, 20.0)
    assert (seen["num_visible"], seen["serving_satellite"]) == (3, 1)


@BOTH_VERSIONS
@pytest.mark.parametrize(
    ("offset_m", "azimuth_deg"),
    [([0, 0, 1e5], 0), ([0, 1e5, 0], 90), ([0, 0, -1e5], 180), ([0, -1e5, 0], 270)],
)
def test_azimuth_counts_from_north_over_east(sees, offset_m: list[float], azimuth_deg: float) -> None:
    seen = sees(np.array([ABOVE_EQUATOR_m + offset_m]), 0, 0, 20.0)
    assert seen["azimuth_deg"] == pytest.approx(azimuth_deg, abs=1e-9)


@BOTH_VERSIONS
def test_elevation_is_measured_from_the_vertical_of_the_ellipsoid(sees) -> None:
    """At 45 degrees north the vertical and the direction from the Earth's centre are 0.19 degrees apart."""
    along_vertical_m = np.array([_core.geodetic_to_ecef([[45.0, 10.0, 500e3]])[0]])
    assert sees(along_vertical_m, 45.0, 10.0, 20.0)["elevation_deg"] == pytest.approx(90, abs=1e-5)


@BOTH_VERSIONS
def test_a_satellite_straight_overhead_has_an_elevation(sees) -> None:
    """Rounding can make the sine of its elevation a little more than 1."""
    for latitude_deg in np.linspace(-90, 90, 181):
        straight_overhead_m = _core.geodetic_to_ecef([[latitude_deg, 10.0, 1000e3]])
        seen = sees(straight_overhead_m, latitude_deg, 10.0, 20.0)
        assert seen["elevation_deg"] == pytest.approx(90, abs=2e-6)


@BOTH_VERSIONS
def test_no_visible_satellite_means_no_service(sees) -> None:
    seen = sees(-ABOVE_EQUATOR_m[None], 0, 0, 20.0)
    assert (seen["num_visible"], seen["serving_satellite"]) == (0, -1)
    assert np.isnan([seen["slant_range_m"], seen["elevation_deg"], seen["azimuth_deg"]]).all()
