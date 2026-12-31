"""The search over every layout: the arguments it rests on, and that it agrees with the other searches."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.certification.every_layout import _columns, search_every_layout
from walkersim.certification.exact_search import read_rows
from walkersim.config import load_preset
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.propagation import walker_star_orbits_with_seam
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.smallest.best_angles import best_design
from walkersim.synthesis.smallest.lasting_gaps import LastingGaps
from walkersim.synthesis.smallest.layouts import (
    STAR_FAMILIES,
    DeltaFamily,
    DeltaLayout,
    Layout,
    StarLayout,
    delta_layout,
    layouts_of_size,
)

DELTA_SEARCH = load_preset("regional_delta")
STAR_SEARCH = load_preset("star")
ZONE = ZoneRequirement(DELTA_SEARCH.latitude_range_deg, DELTA_SEARCH.min_elevation_deg)
HALF_STAGGER, POLAR, NEAR_POLAR = (STAR_FAMILIES[name] for name in ("half-stagger", "polar", "near-polar"))
IN_THE_PAPER_RANGES = DeltaFamily((70.0, 80.0), num_planes_range=(2, 25), sats_per_plane_range=(2, 25))
TOLERANCE_deg = 1.1e-3
"""`check_exactly` stops within 0.001 degrees of the lowest margin."""


def random_layouts(count: int) -> list[tuple[Layout, float, np.ndarray]]:
    """Return Deltas and Stars in turn, each with an orbit height (m) and a value of every angle."""
    random = np.random.default_rng(38)
    cases = []
    for number in range(count):
        num_planes, sats_per_plane = random.integers(2, 12, 2).tolist()
        layout = (
            NEAR_POLAR.layout(num_planes, sats_per_plane)
            if number % 2
            else delta_layout(num_planes, sats_per_plane, int(random.integers(num_planes)))
        )
        first_deg, last_deg = layout.angle_ranges_deg.T
        angles_deg = first_deg + random.uniform(0.3, 0.9, 3) * (last_deg - first_deg)
        cases.append((layout, random.uniform(500e3, 1200e3), angles_deg))
    return cases


@pytest.mark.parametrize(("layout", "orbit_height_m", "angles_deg"), random_layouts(16))
def test_no_design_in_a_box_of_angles_has_a_larger_margin_than_the_gap_found_allows(
    layout: Layout, orbit_height_m: float, angles_deg: np.ndarray
) -> None:
    """Whether the angles change together or one by one, a little or by several degrees."""
    random = np.random.default_rng(layout.num_planes)
    first_deg, last_deg = layout.angle_ranges_deg.T
    for size in (0.0003, 0.003, 0.03):
        half_widths_deg = size * (last_deg - first_deg)
        gaps = LastingGaps(layout, orbit_height_m, ZONE)
        gaps.look_for_gaps(angles_deg, half_widths_deg)
        limit_deg, _ = gaps.largest_margin_in_box(angles_deg, half_widths_deg)
        directions = [*np.eye(3), *-np.eye(3), *random.choice([-1.0, 1.0], (4, 3))]
        for direction in directions:
            design = layout.at(orbit_height_m, angles_deg + direction * half_widths_deg)
            assert check_exactly(design, ZONE).margin_lower_bound_deg <= limit_deg


@pytest.mark.parametrize(("layout", "orbit_height_m", "angles_deg"), random_layouts(8))
def test_the_formula_for_a_box_agrees_with_the_exact_check_at_a_point(
    layout: Layout, orbit_height_m: float, angles_deg: np.ndarray
) -> None:
    gaps = LastingGaps(layout, orbit_height_m, ZONE)
    proven_deg = gaps.prove(angles_deg, np.zeros(3), tolerance_deg=1e-3)
    seen_deg, _ = gaps.largest_margin_in_box(angles_deg, np.zeros(3))
    verdict = check_exactly(layout.at(orbit_height_m, angles_deg), ZONE)
    assert (proven_deg >= 0) == verdict.is_covered
    assert seen_deg >= verdict.margin_lower_bound_deg


def test_a_star_with_half_stagger_is_the_star_of_the_program() -> None:
    star = HALF_STAGGER.layout(5, 7).at(900e3, [33.0, 180 / 7, 90.0])
    expected = walker_star_orbits_with_seam(900e3, 90.0, 5, 7, seam_ratio=(180 - 4 * 33) / 33)
    for one, other in zip(star.orbits(ZONE), expected, strict=True):
        for name in ("radius_m", "inclination_rad", "ascending_node_rad", "argument_of_latitude_rad"):
            assert getattr(one, name) == pytest.approx(getattr(other, name), abs=1e-12)


@pytest.mark.parametrize(("layout", "orbit_height_m", "angles_deg"), random_layouts(8))
def test_the_mirror_image_covers_as_much(
    layout: Layout, orbit_height_m: float, angles_deg: np.ndarray
) -> None:
    """So a range of inclinations on one side of 90 degrees is enough, if every shift is searched."""
    spacing_deg, shift_deg, inclination_deg = angles_deg
    if isinstance(layout, DeltaLayout):
        mirrored = delta_layout(layout.num_planes, layout.sats_per_plane, -layout.phasing % layout.num_planes)
    else:
        mirrored = layout
    mirrored_deg = [spacing_deg, 360 / layout.sats_per_plane - shift_deg, 180 - inclination_deg]
    designs = layout.at(orbit_height_m, angles_deg), mirrored.at(orbit_height_m, mirrored_deg)
    margins_deg = [check_exactly(design, ZONE).lowest_margin_deg for design in designs]
    assert margins_deg[0] == pytest.approx(margins_deg[1], abs=TOLERANCE_deg)


@pytest.mark.parametrize(("layout", "orbit_height_m", "angles_deg"), random_layouts(8))
def test_the_southern_hemisphere_is_covered_like_the_northern(
    layout: Layout, orbit_height_m: float, angles_deg: np.ndarray
) -> None:
    """Half an orbit later every satellite is opposite to where it was, so one band stands for both."""
    south_deg, north_deg = ZONE.latitude_range_deg
    southern = replace(ZONE, latitude_range_deg=(-north_deg, -south_deg))
    design = layout.at(orbit_height_m, angles_deg)
    margins_deg = [check_exactly(design, zone).lowest_margin_deg for zone in (ZONE, southern)]
    assert margins_deg[0] == pytest.approx(margins_deg[1], abs=TOLERANCE_deg)


def test_all_layouts_of_a_size_are_listed() -> None:
    assert [one.num_planes for one in layouts_of_size(6, DeltaFamily())] == [1] + [2] * 2 + [3] * 3 + [6] * 6
    assert [one.num_planes for one in layouts_of_size(6, POLAR)] == [1, 2, 3, 6]
    planes_in_the_paper_ranges = {one.num_planes for one in layouts_of_size(42, IN_THE_PAPER_RANGES)}
    assert planes_in_the_paper_ranges == {2, 3, 6, 7, 14, 21}


def test_the_best_inclination_is_at_least_as_good_as_the_grid() -> None:
    config = replace(DELTA_SEARCH, num_planes_range=(7, 7), sats_per_plane_range=(6, 6))
    best_of_grid_deg = float(np.nanmax(gridsearch(config, 1200e3, num_threads=1).margin_deg))
    found = best_design(ZONE, 1200e3, delta_layout(7, 6, 2))
    assert best_of_grid_deg <= found.margin_deg + 1e-3
    assert found.margin_deg - best_of_grid_deg < 0.05  # half a step of the grid, about 1 degree per degree
    assert best_design(ZONE, 1200e3, delta_layout(7, 6, 3)).best is None


def test_the_star_at_1200_km_equals_the_one_found_by_trying_spacings(tmp_path: Path) -> None:
    """A search in steps of 0.01 degrees of the spacing found 4 x 12 with a margin of 0.5898 degrees."""
    search_every_layout(replace(STAR_SEARCH, orbit_heights_km=(1200,)), tmp_path / "star.csv", 1)
    (found,) = read_rows(tmp_path / "star.csv")
    assert (found["smallest_num_sats"], found["best_num_planes"]) == ("48", "4")
    assert float(found["best_margin_deg"]) == pytest.approx(0.5898, abs=3e-2)


def test_a_star_with_a_gap_of_less_than_ten_metres_is_decided() -> None:
    """Its deepest gap is 0.00006 degrees, at the best of all spacings, 16.8525 degrees."""
    zone = replace(ZONE, min_elevation_deg=30.0)
    layout = replace(HALF_STAGGER.layout(11, 29), spacing_range_deg=(16.85247, 16.85248))
    assert best_design(zone, 510e3, layout).best is None


@pytest.mark.parametrize(
    ("orbit_height_km", "sats_per_plane", "angles", "margin_deg"),
    [(1060, 14, (44.994, 0.3418, 90.0), 0.088), (1050, 14, (44.87965, 0.34853, 90.2488), 0.0087)],
)
def test_the_stars_of_the_second_referee_cover(
    orbit_height_km: int, sats_per_plane: int, angles: tuple[float, float, float], margin_deg: float
) -> None:
    """Found with other code, before this search existed. With half-stagger, 60 satellites are needed."""
    spacing_deg, shift, inclination_deg = angles
    layout = NEAR_POLAR.layout(4, sats_per_plane)
    design = layout.at(orbit_height_km * 1e3, [spacing_deg, shift * 360 / sats_per_plane, inclination_deg])
    verdict = check_exactly(design, ZONE)
    assert verdict.is_covered
    assert verdict.lowest_margin_deg == pytest.approx(margin_deg, abs=TOLERANCE_deg)
    assert best_design(ZONE, orbit_height_km * 1e3, HALF_STAGGER.layout(4, sats_per_plane)).best is None


def test_the_best_polar_star_is_at_least_as_good_as_the_one_of_the_second_referee() -> None:
    found = best_design(ZONE, 1060e3, POLAR.layout(4, 14))
    assert found.margin_deg >= 0.088
    assert found.margin_deg == check_exactly(found.best, ZONE, 1e-4).margin_lower_bound_deg


@pytest.mark.parametrize("layout", [POLAR.layout(4, 14), delta_layout(7, 6, 2)])
def test_the_design_in_the_file_is_the_one_that_was_proven(layout: Layout) -> None:
    """Its angles have few decimals, and the file has all of them."""
    result = best_design(ZONE, 1200e3, layout)
    row = _columns(layout, result)
    assert float(row["inclination_deg"]) == result.best.inclination_deg
    assert float(row["phasing"]) == result.best.phasing
    assert len(row["inclination_deg"]) <= 8
    if isinstance(layout, StarLayout):
        assert float(row["plane_spacing_deg"]) == result.best.plane_spacing_deg
        assert len(row["shift"]) <= 8


def test_a_gap_that_is_hard_to_find_does_not_leave_a_layout_undecided() -> None:
    """The random search for gaps misses the deepest one of this Delta, so only a proof can settle its best
    inclination."""
    found = best_design(ZONE, 890e3, delta_layout(69, 1, 19))
    assert found.margin_deg == pytest.approx(0.1227, abs=1e-3)


def test_no_star_of_55_satellites_covers_at_1050_km_with_11_planes() -> None:
    assert best_design(ZONE, 1050e3, NEAR_POLAR.layout(11, 5)).best is None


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


def test_layouts_of_an_orbit_height_that_was_not_finished_are_written_once(tmp_path: Path) -> None:
    """The layouts are written before the row of their height, so a search can stop between the two."""
    config = replace(
        DELTA_SEARCH, num_planes_range=(7, 7), sats_per_plane_range=(6, 6), orbit_heights_km=(1190, 1200)
    )
    path, layouts_path = tmp_path / "delta.csv", tmp_path / "delta_layouts.csv"
    search_every_layout(config, path, 1, within_ranges=True)
    layouts = layouts_path.read_text()
    path.write_text("".join(path.read_text().splitlines(keepends=True)[:2]))  # without 1190 km
    search_every_layout(config, path, 1, within_ranges=True)
    assert layouts_path.read_text() == layouts
    assert len(read_rows(path)) == 2


def test_ranges_without_a_covering_design_are_an_error(tmp_path: Path) -> None:
    config = replace(DELTA_SEARCH, num_planes_range=(2, 3), sats_per_plane_range=(2, 3))
    with pytest.raises(ValueError, match="no constellation within the ranges covers at 1200 km"):
        search_every_layout(config, tmp_path / "none.csv", 1, within_ranges=True)
