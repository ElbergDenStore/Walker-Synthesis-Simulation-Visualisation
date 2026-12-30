"""Verdicts on whole designs: the simulation kernel must agree with every gap and every cover."""

from dataclasses import replace

import numpy as np
import pytest

from walkersim.certification.exact_check import (
    EARTH_AXIS_FRAME,
    PAPER_FRAME,
    Design,
    ZoneRequirement,
    check_exactly,
    find_gap,
    is_confirmed_by_simulation,
)
from walkersim.certification.exact_search import search_exactly
from walkersim.certification.gap_size import measure_gaps
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced
from walkersim.coverage import simulate_coverage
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
    assert ZONE.axis_motion_deg == pytest.approx(0.006, abs=0.001)
    assert replace(ZONE, earth_frame=EARTH_AXIS_FRAME).axis_motion_deg == 0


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
