"""Verdicts on whole designs: the simulation kernel must agree with every gap and every cover."""

import re
import time
from dataclasses import replace
from math import inf, nan

import numpy as np
import pytest

from walkersim.certification.exact_search import search_exactly
from walkersim.certification.gap_size import measure_gaps
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.exact_check import (
    EARTH_AXIS_FRAME,
    PAPER_FRAME,
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.propagation import kepler_propagator

ZONE = ZoneRequirement(load_preset("regional_delta").latitude_range_deg, 20.0)
COVERING = Design("delta", 1000e3, 76.818182, 4, 14, 2)
WITH_GAP = Design("delta", 1000e3, 75.5, 4, 14, 2)


@pytest.mark.parametrize("earth_frame", [PAPER_FRAME, EARTH_AXIS_FRAME])
def test_the_place_of_a_gap_is_uncovered_in_the_simulation(earth_frame):
    zone = replace(ZONE, earth_frame=earth_frame)
    for verdict in (check_exactly(WITH_GAP, zone), find_gap(WITH_GAP, zone)):
        assert verdict.has_gap and not verdict.is_covered
        assert is_confirmed_by_simulation(WITH_GAP, zone, verdict)


def test_the_paper_s_1000_km_design_covers_all_year_and_its_worst_place_is_covered_in_the_simulation():
    verdict = check_exactly(COVERING, ZONE)
    assert verdict.is_covered_for_a_year
    assert find_gap(COVERING, ZONE).is_covered
    assert not is_confirmed_by_simulation(COVERING, ZONE, verdict)
    # Raising the limit past the margin uncovers the same place, so it is the critical one.
    stricter = replace(ZONE, min_elevation_deg=20 + 4 * verdict.lowest_margin_deg)
    assert is_confirmed_by_simulation(COVERING, stricter, verdict)


def test_a_margin_below_the_tolerance_still_gets_a_verdict():
    verdict = check_exactly(COVERING, ZONE, tolerance_deg=1.0)
    assert verdict.is_covered != verdict.has_gap


def test_the_earth_s_axis_moves_by_six_thousandths_of_a_degree_in_a_year():
    assert replace(ZONE, earth_frame=PAPER_FRAME).axis_motion_deg == pytest.approx(0.006, abs=0.001)
    assert ZONE.axis_motion_deg == 0


def test_the_measured_gap_is_what_random_users_at_random_times_find():
    sparse = Design("delta", 1000e3, 74.0, 4, 13, 2)
    gaps = measure_gaps(sparse, ZONE)
    random = np.random.default_rng(0)
    south, north = np.sin(np.radians(ZONE.latitude_range_deg))
    latitude_deg = np.degrees(np.arcsin(random.uniform(south, north, 3000)))
    coverage = simulate_coverage(
        kepler_propagator(sparse.orbits(ZONE), ZONE.start_time_utc),
        latitude_deg,
        random.uniform(-180, 180, 3000),
        random.uniform(0, 3e6, 3000),
        ZONE.min_elevation_deg,
        num_threads=2,
    )
    share = 1 - coverage.coverage_probability_pct.mean() / 100
    assert gaps.area_time_share == pytest.approx(share, rel=0.1)
    assert gaps.area_time_share < gaps.time_share <= 1
    assert measure_gaps(COVERING, ZONE).area_time_share == 0


def test_the_exact_search_finds_the_smallest_design_of_a_small_grid(tmp_path):
    config = replace(
        load_preset("regional_delta"),
        orbit_heights_km=EvenlySpaced(first=1190, last=1200, count=2),
        num_planes_range=(6, 7),
        sats_per_plane_range=(6, 7),
        inclination_deg=EvenlySpaced(first=71, last=73, count=5),
    )
    search_exactly(config, EARTH_AXIS_FRAME, tmp_path / "small", num_processes=2)
    lines = (tmp_path / "small.csv").read_text().splitlines()
    # 36 satellites (6 x 6) fail everywhere: 30 candidates. 42 satellites are 6 x 7 and 7 x 6.
    assert lines[1].startswith("1200.0,42,") and ",30,30," in lines[1]
    assert lines[2].startswith("1190.0,42,") and ",30,0," in lines[2]
    designs = (tmp_path / "small_designs.csv").read_text()
    assert "1200,42,7,6,2,72.500000" in designs


@pytest.mark.parametrize("min_elevation_deg", [0.0, 1e-9, 5.0])
def test_one_satellite_does_not_cover_the_equator_at_any_minimum_elevation(min_elevation_deg):
    alone, zone = Design("delta", 1000e3, 60.0, 1, 1, 0), ZoneRequirement((-10.0, 10.0), min_elevation_deg)
    for verdict in (check_exactly(alone, zone), find_gap(alone, zone)):
        assert verdict.has_gap and not verdict.is_covered
        assert is_confirmed_by_simulation(alone, zone, verdict)
    # The worst place is where the satellite stands straight below, on the other side of the Earth.
    assert check_exactly(alone, zone).best_elevation_deg < -85


def test_a_design_can_cover_down_to_the_horizon():
    many, zone = Design("delta", 1200e3, 55.0, 8, 8, 1), ZoneRequirement((-10.0, 10.0), 0.0)
    verdict = check_exactly(many, zone)
    assert verdict.is_covered and verdict.best_elevation_deg > 0
    assert find_gap(many, zone).is_covered


def test_a_phasing_between_two_whole_numbers_is_refused_for_a_delta():
    with pytest.raises(ValueError, match="phasing is 1.5"):
        Design("delta", 1000e3, 76.818182, 4, 14, 1.5)
    assert Design("star", 1000e3, 90.0, 5, 13, 2.5).phasing == 2.5  # half a spacing, which a star always has


def test_the_allowance_for_the_axis_uses_the_rate_of_the_satellites():
    """Tilting the axis moves the points and their verticals together, as if the satellites moved."""
    zone = replace(ZONE, earth_frame=PAPER_FRAME)
    geometry = margin_geometry(COVERING.orbit_radius_m, 20.0, ZONE.latitude_range_deg)
    allowance_deg = check_exactly(COVERING, zone).allowance_deg
    assert allowance_deg == pytest.approx(geometry.rate_per_orbit_angle * zone.axis_motion_deg, rel=1e-12)
    assert allowance_deg != pytest.approx(geometry.rate_per_ground_angle * zone.axis_motion_deg, rel=1e-4)


# One plane above the equator: a satellite stands equally low for a whole curve of places and times.
EQUATORIAL = Design("delta", 8000e3, 0.0, 1, 6, 0)


def equatorial_zone(margin_deg: float) -> ZoneRequirement:
    """Return a band around the equator in which the lowest margin of `EQUATORIAL` is about this."""
    pattern = Pattern(EQUATORIAL.orbits(ZONE), np.eye(3))
    corner = np.array([[np.radians(10), 0.0, np.radians(30)]])  # half way between two satellites
    elevation_deg = float(np.degrees(np.arcsin(pattern.highest_satellite(corner)[0])))
    slope = 1.7  # degrees of elevation per degree of central angle, about
    return ZoneRequirement((-10.0, 10.0), elevation_deg - slope * margin_deg)


@pytest.mark.parametrize("check", [check_exactly, find_gap])
def test_a_margin_of_almost_zero_along_a_curve_ends_undecided_and_says_between_what(check):
    begin_s = time.monotonic()
    verdict = check(EQUATORIAL, equatorial_zone(1e-6))
    assert time.monotonic() - begin_s < 30
    assert verdict.is_undecided and not verdict.is_covered and not verdict.has_gap
    assert -0.1 < verdict.margin_lower_bound_deg < 0 <= verdict.lowest_margin_deg < 0.1


def test_the_same_design_is_decided_where_its_margin_is_clear():
    assert find_gap(EQUATORIAL, equatorial_zone(0.5)).is_covered
    assert find_gap(EQUATORIAL, equatorial_zone(-0.5)).has_gap


ALONE = Design("delta", 1000e3, 60.0, 1, 1, 0)
"""One satellite, so any verdict but a gap is wrong."""
TROPICS = ZoneRequirement((-10.0, 10.0), 0.0)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *(("orbit_height_m", value) for value in (nan, inf, -100e3, 0.0)),
        *(("inclination_deg", value) for value in (nan, inf, -inf)),
        *((field, value) for field in ("num_planes", "sats_per_plane") for value in (0, -1, nan, 4.5)),
        *(("phasing", value) for value in (nan, inf)),
        ("kind", "Star"),  # would be read as a delta
    ],
)
def test_a_design_without_a_meaning_is_refused(field, value):
    with pytest.raises(ValueError, match=f"Design.{field} is {value!r}, expected"):
        replace(ALONE, **{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *(("min_elevation_deg", value) for value in (nan, inf, -91.0, 100.0)),
        *(("latitude_range_deg", (-10.0, value)) for value in (nan, inf, 95.0, -20.0)),
        *(("latitude_range_deg", (value, 10.0)) for value in (nan, -inf, -95.0, 20.0)),
    ],
)
def test_a_zone_without_a_meaning_is_refused(field, value):
    with pytest.raises(ValueError, match=re.escape(f"ZoneRequirement.{field} is {value!r}, expected")):
        replace(TROPICS, **{field: value})


@pytest.mark.parametrize("check", [check_exactly, find_gap])
def test_the_ends_of_what_is_allowed_are_never_called_covered_wrongly(check):
    assert check(ALONE, replace(TROPICS, latitude_range_deg=(10.0, 10.0))).has_gap  # a single parallel
    assert check(ALONE, replace(TROPICS, latitude_range_deg=(-90.0, 90.0))).has_gap
    assert check(ALONE, replace(TROPICS, min_elevation_deg=90.0)).has_gap
    assert check(replace(ALONE, orbit_height_m=1.0), TROPICS).has_gap


@pytest.mark.parametrize("check", [check_exactly, find_gap])
@pytest.mark.parametrize("tolerance_deg", [-1.0, 0.0, nan, inf])
def test_no_tolerance_makes_a_design_with_a_gap_covered(check, tolerance_deg):
    assert not check(WITH_GAP, ZONE, tolerance_deg).is_covered
