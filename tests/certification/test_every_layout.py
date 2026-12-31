"""The search over every layout: the arguments it rests on, and that it agrees with the other searches."""

import csv
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.certification.every_layout import best_design, search_every_layout
from walkersim.certification.exact_search import read_rows
from walkersim.certification.layouts import DeltaLayout, Layout, StarLayout, layouts_of_size
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.margin import margin_geometry
from walkersim.synthesis.gridsearch import gridsearch

DELTA_SEARCH = load_preset("regional_delta")
STAR_SEARCH = load_preset("star")
ZONE = ZoneRequirement(DELTA_SEARCH.latitude_range_deg, DELTA_SEARCH.min_elevation_deg)
STAR_BASELINE = Path(__file__).parents[2] / "data/baseline/walker_star.csv"


def random_layouts(count: int) -> list[tuple[Layout, float, float]]:
    """Return layouts with an orbit height (m) and a value of the open angle (degrees)."""
    random = np.random.default_rng(38)
    cases = []
    for number in range(count):
        num_planes, sats_per_plane = random.integers(2, 12, 2).tolist()
        phasing = int(random.integers(num_planes))
        layout = (
            StarLayout(num_planes, sats_per_plane)
            if number % 2
            else DeltaLayout(num_planes, sats_per_plane, phasing)
        )
        lowest_deg, highest_deg = layout.open_range_deg
        share = random.uniform(0.3, 0.9)
        cases.append((layout, random.uniform(500e3, 1200e3), lowest_deg + share * (highest_deg - lowest_deg)))
    return cases


@pytest.mark.parametrize(("layout", "orbit_height_m", "angle_deg"), random_layouts(16))
def test_the_margin_changes_no_faster_with_the_open_angle_than_assumed(
    layout: Layout, orbit_height_m: float, angle_deg: float
) -> None:
    design = layout.at(orbit_height_m, angle_deg)
    geometry = margin_geometry(design.orbit_radius_m, ZONE.min_elevation_deg, ZONE.latitude_range_deg)
    margin_deg = check_exactly(design, ZONE).lowest_margin_deg
    for change_deg in (-0.05, 0.05, 0.5):
        changed = check_exactly(layout.at(orbit_height_m, angle_deg + change_deg), ZONE)
        largest_deg = geometry.rate_per_orbit_angle * layout.largest_move * abs(change_deg)
        assert abs(changed.lowest_margin_deg - margin_deg) <= largest_deg + 1e-3


@pytest.mark.parametrize(("layout", "orbit_height_m", "angle_deg"), random_layouts(12)[::2])
def test_the_mirror_image_of_a_delta_covers_as_much(
    layout: DeltaLayout, orbit_height_m: float, angle_deg: float
) -> None:
    mirrored = replace(layout, phasing=(layout.num_planes - layout.phasing) % layout.num_planes)
    designs = layout.at(orbit_height_m, angle_deg), mirrored.at(orbit_height_m, 180 - angle_deg)
    margins_deg = [check_exactly(design, ZONE).lowest_margin_deg for design in designs]
    assert margins_deg[0] == pytest.approx(margins_deg[1], abs=1.1e-3)


@pytest.mark.parametrize(("layout", "orbit_height_m", "angle_deg"), random_layouts(8))
def test_the_southern_hemisphere_is_covered_like_the_northern(
    layout: Layout, orbit_height_m: float, angle_deg: float
) -> None:
    """Half an orbit later every satellite is opposite to where it was, so one band stands for both."""
    south_deg, north_deg = ZONE.latitude_range_deg
    southern = replace(ZONE, latitude_range_deg=(-north_deg, -south_deg))
    design = layout.at(orbit_height_m, angle_deg)
    margins_deg = [check_exactly(design, zone).lowest_margin_deg for zone in (ZONE, southern)]
    assert margins_deg[0] == pytest.approx(margins_deg[1], abs=1.1e-3)


def test_all_layouts_of_a_size_are_listed() -> None:
    assert [one.num_planes for one in layouts_of_size("delta", 6)] == [1] + [2] * 2 + [3] * 3 + [6] * 6
    assert [one.num_planes for one in layouts_of_size("star", 6)] == [1, 2, 3, 6]
    planes_in_the_paper_ranges = {one.num_planes for one in layouts_of_size("delta", 42, DELTA_SEARCH)}
    assert planes_in_the_paper_ranges == {2, 3, 6, 7, 14, 21}


def test_the_best_inclination_is_at_least_as_good_as_the_grid() -> None:
    config = replace(DELTA_SEARCH, num_planes_range=(7, 7), sats_per_plane_range=(6, 6))
    best_of_grid_deg = float(np.nanmax(gridsearch(config, 1200e3, num_threads=1).margin_deg))
    found = best_design(ZONE, 1200e3, DeltaLayout(7, 6, 2))
    assert best_of_grid_deg <= found.margin_deg + 1e-3
    assert found.margin_deg - best_of_grid_deg < 0.05  # half a step of the grid, about 1 degree per degree
    assert best_design(ZONE, 1200e3, DeltaLayout(7, 6, 3)).best is None


def test_a_star_equals_the_baseline_which_was_found_in_another_way(tmp_path: Path) -> None:
    search_every_layout(replace(STAR_SEARCH, orbit_heights_km=(1200,)), tmp_path / "star.csv", 1)
    (found,) = read_rows(tmp_path / "star.csv")
    with STAR_BASELINE.open(newline="", encoding="utf-8") as file:
        baseline = next(row for row in csv.DictReader(file) if row["orbit_height_km"] == "1200")
    assert found["smallest_num_sats"] == baseline["smallest_num_sats"] == "48"
    assert float(found["best_margin_deg"]) == pytest.approx(float(baseline["smallest_margin_deg"]), abs=3e-2)


def test_a_star_with_a_gap_of_less_than_ten_metres_is_decided() -> None:
    """Its deepest gap is 0.00006 degrees, at the best of all spacings, 16.8525 degrees."""
    zone = replace(ZONE, min_elevation_deg=30.0)
    assert best_design(zone, 510e3, StarLayout(11, 29), range_deg=(16.85247, 16.85248)).best is None


def test_a_stopped_search_continues(tmp_path: Path) -> None:
    config = replace(DELTA_SEARCH, num_planes_range=(6, 7), sats_per_plane_range=(6, 7))
    whole, resumed = tmp_path / "whole.csv", tmp_path / "resumed.csv"
    search_every_layout(replace(config, orbit_heights_km=(1190, 1200)), whole, 1, within_ranges=True)
    search_every_layout(replace(config, orbit_heights_km=(1200,)), resumed, 1, within_ranges=True)
    search_every_layout(replace(config, orbit_heights_km=(1190, 1200)), resumed, 1, within_ranges=True)
    without_times = [
        [{name: row[name] for name in row if name != "wall_time_s"} for row in read_rows(path)]
        for path in (whole, resumed)
    ]
    assert without_times[0] == without_times[1]
    assert [row["smallest_num_sats"] for row in read_rows(whole)] == ["42", "42"]


def test_ranges_without_a_covering_design_are_an_error(tmp_path: Path) -> None:
    config = replace(DELTA_SEARCH, num_planes_range=(2, 3), sats_per_plane_range=(2, 3))
    with pytest.raises(ValueError, match="no constellation within the ranges covers at 1200 km"):
        search_every_layout(config, tmp_path / "none.csv", 1, within_ranges=True)
