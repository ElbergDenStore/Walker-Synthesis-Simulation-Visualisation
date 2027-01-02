"""The search for the worst point against dense grids of users and phases."""

import numpy as np
import pytest

from walkersim.certification.brute_force import (
    random_design,
    worst_elevation_by_grid_deg,
    worst_elevation_deg,
)
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage import worst_point
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.exact_coverage.margin import MarginGeometry
from walkersim.exact_coverage.worst_point import Pattern, find_worst_point
from walkersim.propagation import walker_delta_orbits

SOUTH, NORTH = np.radians([50.0, 70.0])


@pytest.mark.parametrize("seed", range(4))
def test_the_worst_point_at_one_time_is_that_of_a_dense_grid(seed):
    design = random_design(np.random.default_rng(seed))
    zone = ZoneRequirement((35.0, 50.0), 20.0)
    exact_deg = worst_elevation_deg(design, zone, seconds=1234.0)
    grid_deg = worst_elevation_by_grid_deg(design, zone, seconds=1234.0)
    # The search may stop 1e-4 degrees of central angle early, a few times that in elevation.
    assert exact_deg == pytest.approx(grid_deg, abs=1e-3)


def small_case(min_elevation_deg: float):
    pattern = Pattern(walker_delta_orbits(1200e3, 65.0, 6, 9, 1), np.eye(3))
    geometry = MarginGeometry(pattern.orbit_radius_m, min_elevation_deg, (50.0, 70.0))
    ranges = ((SOUTH, NORTH), (0.0, 2 * np.pi / 6), (0.0, 2 * np.pi / 9))
    return pattern, geometry, ranges


def test_no_point_at_any_phase_is_below_the_lower_bound():
    pattern, geometry, ranges = small_case(20.0)
    worst = find_worst_point(pattern, geometry, *ranges, tolerance=np.radians(1e-3))
    axes = [
        np.linspace(first, last, count) for (first, last), count in zip(ranges, (81, 121, 81), strict=True)
    ]
    points = np.stack([axis.ravel() for axis in np.meshgrid(*axes, indexing="ij")], axis=1)
    lowest_on_grid = min(
        geometry.margin(pattern.highest_satellite(part)).min() for part in np.array_split(points, 100)
    )
    assert worst.lower_bound <= worst.margin <= lowest_on_grid
    assert worst.margin - worst.lower_bound <= np.radians(1e-3) * (1 + 1e-9)
    assert lowest_on_grid - worst.margin < np.radians(0.5)


def test_turning_a_delta_by_one_plane_changes_nothing():
    pattern, geometry, (latitudes, longitudes, phases) = small_case(20.0)
    one_plane = find_worst_point(pattern, geometry, latitudes, longitudes, phases)
    all_planes = find_worst_point(pattern, geometry, latitudes, (0.0, 2 * np.pi), phases)
    assert one_plane.margin == pytest.approx(all_planes.margin, abs=np.radians(1e-3))


def test_the_quick_answer_agrees_with_the_lowest_margin():
    pattern, geometry, ranges = small_case(20.0)
    lowest = find_worst_point(pattern, geometry, *ranges)
    # The minimum elevation at which the worst point is just covered lies between these two.
    limits_deg = np.degrees(
        np.arcsin(pattern.highest_satellite(np.array([[lowest.latitude, lowest.longitude, lowest.phase]])))
    )[0] + np.array([-0.05, 0.05])
    outcomes = []
    for limit_deg in limits_deg:
        pattern, geometry, ranges = small_case(float(limit_deg))
        outcomes.append(find_worst_point(pattern, geometry, *ranges, stop_at_gap=True))
    assert outcomes[0].lower_bound >= 0
    assert outcomes[1].margin < 0


def test_every_satellite_of_a_delta_stands_higher_from_a_greater_orbit_height():
    # The exact search relies on this: a gap at one height is also there at every lower one.
    points = np.random.default_rng(0).uniform([-1.5, 0, 0], [1.5, 2 * np.pi, 1], (20_000, 3))
    lower, higher = (
        Pattern(walker_delta_orbits(height_m, 65.0, 6, 9, 1), np.eye(3)).highest_satellite(points)
        for height_m in (600e3, 610e3)
    )
    assert np.all(higher > lower)


def test_a_zone_without_any_satellite_in_view_has_a_gap_as_deep_as_the_way_to_the_satellite():
    pattern = Pattern(walker_delta_orbits(600e3, 20.0, 4, 5, 1), np.eye(3))
    geometry = MarginGeometry(pattern.orbit_radius_m, 20.0, (70.0, 85.0))
    worst = find_worst_point(pattern, geometry, tuple(np.radians([70.0, 85.0])), (0.0, 1.0), (0.0, 1.0))
    assert worst.margin < -np.radians(30)
    assert worst.lower_bound >= worst.margin - np.radians(1.01e-3)


@pytest.mark.filterwarnings("ignore:invalid value encountered:RuntimeWarning")
@pytest.mark.parametrize("stop_at_gap", [False, True])
@pytest.mark.parametrize(
    ("orbit_height_m", "inclination_deg", "min_elevation_deg", "latitude_range_deg"),
    [
        (np.nan, 65.0, 0.0, (-10.0, 10.0)),
        (-100e3, 65.0, 0.0, (-10.0, 10.0)),
        (1200e3, np.nan, 0.0, (-10.0, 10.0)),
        (1200e3, 65.0, np.nan, (-10.0, 10.0)),
        (1200e3, 65.0, 0.0, (-10.0, np.nan)),
    ],
    ids=["height", "height below the ground", "inclination", "minimum elevation", "latitude of the rates"],
)
def test_a_margin_or_a_bound_that_is_not_a_number_is_an_error_and_not_a_proof(
    orbit_height_m, inclination_deg, min_elevation_deg, latitude_range_deg, stop_at_gap
):
    pattern = Pattern(walker_delta_orbits(orbit_height_m, inclination_deg, 1, 1, 0), np.eye(3))
    geometry = MarginGeometry(pattern.orbit_radius_m, min_elevation_deg, latitude_range_deg)
    everywhere = ((-0.1, 0.1), (0.0, 2 * np.pi), (0.0, 2 * np.pi))
    with pytest.raises(ArithmeticError, match="not a finite number"):
        find_worst_point(pattern, geometry, *everywhere, stop_at_gap=stop_at_gap)


def test_rates_that_are_not_a_number_are_an_error_even_if_every_margin_is_one():
    pattern, geometry, ranges = small_case(20.0)
    geometry.rate_per_orbit_angle = np.nan
    with pytest.raises(ArithmeticError, match="not a finite number"):
        find_worst_point(pattern, geometry, *ranges)


@pytest.mark.parametrize("which", [0, 1, 2], ids=["latitude", "longitude", "phase"])
@pytest.mark.parametrize("wrong", ["reversed", "not a number"])
def test_a_range_that_does_not_ascend_is_refused(which, wrong):
    pattern, geometry, ranges = small_case(20.0)
    first, last = ranges[which]
    ranges = list(ranges)
    ranges[which] = (last, first) if wrong == "reversed" else (first, np.nan)
    with pytest.raises(ValueError, match="does not ascend"):
        find_worst_point(pattern, geometry, *ranges)


def test_a_search_that_gives_up_before_its_first_box_has_no_proof(monkeypatch):
    pattern, geometry, ranges = small_case(20.0)
    monkeypatch.setattr(worst_point, "MAX_POINTS", 100)  # the first look takes 64, the first boxes more
    with pytest.raises(ArithmeticError, match="not a finite number"):
        find_worst_point(pattern, geometry, *ranges)


def test_a_single_phase_is_a_range():
    pattern, geometry, (latitudes, longitudes, _) = small_case(20.0)
    worst = find_worst_point(pattern, geometry, latitudes, longitudes, (0.05, 0.05))
    assert worst.phase == 0.05
    assert 0 <= worst.margin - worst.lower_bound <= np.radians(1e-3) * (1 + 1e-9)


# 56 satellites that cover this band from 1000 km, but not from 600 km.
BAND_deg = (54.6, 83.7)


def whole_search(geometry: MarginGeometry, orbit_height_m: float, latitude_range_deg=BAND_deg):
    """Search the band at all times for the design of `BAND_deg` at an orbit height."""
    pattern = Pattern(walker_delta_orbits(orbit_height_m, 76.818182, 4, 14, 2), np.eye(3))
    latitudes = tuple(np.radians(latitude_range_deg))
    return find_worst_point(pattern, geometry, latitudes, (0.0, 2 * np.pi / 4), (0.0, 2 * np.pi / 14))


def geometry_at(orbit_height_m: float, latitude_range_deg=BAND_deg) -> MarginGeometry:
    return MarginGeometry(EARTH_RADIUS_EQUATOR_m + orbit_height_m, 20.0, latitude_range_deg)


def test_the_design_of_the_tests_below_covers_only_from_the_greater_height():
    assert whole_search(geometry_at(1000e3), 1000e3).lower_bound > 0
    assert whole_search(geometry_at(600e3), 600e3).margin < 0


def test_orbits_of_several_heights_are_refused():
    high, low = (walker_delta_orbits(height_m, 76.818182, 4, 14, 2) for height_m in (1000e3, 600e3))
    with pytest.raises(ValueError, match="one height"):
        Pattern([high[0], *low[1:]], np.eye(3))


def test_one_orbit_without_a_height_is_an_error():
    orbits = walker_delta_orbits(1000e3, 76.818182, 4, 14, 2)
    pattern = Pattern([*orbits[1:], *walker_delta_orbits(np.nan, 76.818182, 1, 1, 0)], np.eye(3))
    with pytest.raises(ArithmeticError, match="orbit radius is not a finite number"):
        find_worst_point(pattern, geometry_at(1000e3), tuple(np.radians(BAND_deg)), (0.0, 1.0), (0.0, 1.0))


def test_a_geometry_for_another_orbit_height_is_refused():
    with pytest.raises(ValueError, match="orbit radius"):
        whole_search(geometry_at(1000e3), 600e3)


@pytest.mark.parametrize("band_deg", [(0.0, 10.0), (54.6, 83.6), (54.7, 83.7)])
def test_a_geometry_for_other_latitudes_than_those_searched_is_refused(band_deg):
    with pytest.raises(ValueError, match="latitudes"):
        whole_search(geometry_at(1000e3, band_deg), 1000e3)


def test_a_geometry_may_be_for_more_latitudes_than_those_searched():
    part_deg = (60.0, 70.0)
    of_the_part = whole_search(geometry_at(1000e3, part_deg), 1000e3, part_deg)
    of_the_band = whole_search(geometry_at(1000e3), 1000e3, part_deg)
    assert of_the_band.margin == pytest.approx(of_the_part.margin, abs=np.radians(2e-3))
