"""The grid that is laid for SGP4 around designs proven for circles, from results built by hand."""

from dataclasses import replace
from pathlib import Path

import numpy as np

from tests.synthesis.smallest.by_hand import height, kind, search
from walkersim.config.toml_files import load_config, save_config
from walkersim.synthesis.candidates import candidate_grid
from walkersim.synthesis.smallest.search_result import SmallestSearchResult
from walkersim.synthesis.smallest.sgp4_grid import (
    MOST_DESIGNS,
    SIZES_THAT_COUNT,
    grid_around,
    kinds_in_order,
    num_designs,
)

FOUND = search(height(kind("delta", (45, 9), (52, 4), (68, 2), to=90), kind("star", (52, 4), to=104)))


def with_inclinations(found: SmallestSearchResult, *inclinations_deg: float) -> SmallestSearchResult:
    """Return the search with other inclinations of its Deltas, in their order."""
    (one,) = found.heights
    deltas, *others = one.kinds
    designs = tuple(
        replace(design, inclination_deg=angle)
        for design, angle in zip(deltas.designs, inclinations_deg, strict=True)
    )
    return replace(found, heights=(replace(one, kinds=(replace(deltas, designs=designs), *others)),))


def test_the_grid_goes_past_the_proven_designs_on_every_side() -> None:
    found = with_inclinations(FOUND, 75.4, 78.65, 30.0)  # the last is too large to be near the answer
    grid = grid_around(found, "delta")
    assert (grid.propagator, grid.verification) == ("sgp4", "sampled")
    assert (grid.min_num_sats, grid.max_num_sats) == (40, 57)
    assert grid.num_planes_range == (1, 25)
    angles = grid.inclination_deg
    assert (angles.first, angles.last, angles.count) == (70.375, 83.75, 108)
    np.testing.assert_array_equal(np.diff(angles.values()), 0.125)
    candidates = candidate_grid(grid)
    assert candidates["num_sats"].max() == 57
    for sats, planes in ((40, 4), (45, 9), (46, 23), (57, 3)):
        is_there = (candidates["num_sats"] == sats) & (candidates["num_planes"] == planes)
        assert np.count_nonzero(is_there) == planes * 108  # with every phasing


def test_what_a_person_allows_limits_the_grid_too() -> None:
    found = with_inclinations(
        search(FOUND.heights[0], max_num_planes=9, inclination_range_deg=(74.0, 76.3)), 75.0, 75.0, 75.0
    )
    grid = grid_around(found, "delta")
    assert grid.num_planes_range == (1, 9)
    assert (grid.inclination_deg.first, grid.inclination_deg.last) == (74.0, 76.3)
    assert np.diff(grid.inclination_deg.values()).max() <= 0.125


def test_the_grid_has_the_planes_of_the_smallest_design_while_that_is_affordable() -> None:
    few = grid_around(search(height(kind("delta", (35, 35), to=70))), "delta")
    assert few.num_planes_range == (1, 35)
    many = grid_around(search(height(kind("delta", (118, 118), to=236))), "delta")
    assert many.num_planes_range == (1, 25)
    for grid, smallest in ((few, 35), (many, 118)):
        up_to = SIZES_THAT_COUNT * smallest
        candidates = candidate_grid(grid)
        sizes = candidates["num_sats"]
        counted = np.count_nonzero((sizes >= grid.min_num_sats) & (sizes <= up_to))
        assert num_designs(grid, up_to) == counted <= MOST_DESIGNS


def test_the_grid_of_stars_has_the_proven_distance_between_planes_to_within_a_step() -> None:
    proven = FOUND.heights[0].kinds[1].designs[0]
    found = search(
        height(replace(FOUND.heights[0].kinds[1], designs=(replace(proven, plane_spacing_deg=46.49),)))
    )
    grid = grid_around(found, "star")
    assert grid.inclination_deg.count == 1 and grid.inclination_deg.first == 90
    seams_deg = grid.seam_ratio.values() * 46.49
    assert np.diff(seams_deg).max() <= 0.5
    assert np.abs(180 / (3 + grid.seam_ratio.values()) - 46.49).min() < 0.1
    candidates = candidate_grid(grid)
    assert num_designs(grid, grid.max_num_sats) == np.count_nonzero(
        (candidates["num_sats"] >= grid.min_num_sats) & (candidates["num_planes"] > 1)
    ) + grid.seam_ratio.count * np.count_nonzero(
        (candidates["num_sats"] >= grid.min_num_sats) & (candidates["num_planes"] == 1)
    )


def test_the_second_kind_is_searched_for_fewer_satellites_only() -> None:
    assert kinds_in_order(FOUND) == ["delta", "star"]  # 90 % of 52 are more than 45
    close = search(height(kind("delta", (118, 118), to=236), kind("star", (120, 6), to=240)))
    assert kinds_in_order(close) == ["star", "delta"]
    assert grid_around(FOUND, "star", fewer_than=45) is None
    assert grid_around(close, "delta", fewer_than=126).max_num_sats == 125
    assert kinds_in_order(search(height(kind("delta", to=90, at_any_size=True)))) == []


def test_places_in_the_south_are_tested_there() -> None:
    assert grid_around(FOUND, "delta").latitude_range_deg == (50, 60)
    assert grid_around(FOUND, "delta", side="south").latitude_range_deg == (-60, -50)
    assert grid_around(FOUND, "delta", side="both").latitude_range_deg == (50, 60)


def test_the_orbit_height_is_that_of_the_answer() -> None:
    found = search(
        height(kind("delta", (60, 6), to=120), height_km=800),
        height(kind("delta", (40, 5), to=80), height_km=1200),
    )
    assert grid_around(found, "delta").orbit_heights_km == (1200,)


def test_a_grid_is_an_ordinary_configuration_that_can_be_run_again(tmp_path: Path) -> None:
    for name in ("delta", "star"):
        grid = grid_around(FOUND, name)
        save_config(grid, tmp_path / "config.toml")
        assert load_config(tmp_path / "config.toml") == grid
