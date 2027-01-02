"""The search at one orbit height: it finds what trying everything finds, and what is stored."""

import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.config import load_config
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly, find_gap
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.parallel import parallel_map
from walkersim.synthesis.smallest.found_design import FoundDesign, unbeaten
from walkersim.synthesis.smallest.layouts import (
    STAR_FAMILIES,
    DeltaFamily,
    Family,
    Layout,
    layouts_of_size,
)
from walkersim.synthesis.smallest.search import FamilySearch, with_larger_margin

EXPERIMENTS = Path(__file__).parents[3] / "data/reviewer_experiments"
CONFIGS = Path(__file__).parents[3] / "configs"
PAPER_ZONE = ZoneRequirement((54.583333333333336, 83.66666666666667), 20.0)
PAPER_RANGES = DeltaFamily((70.0, 80.0), num_planes_range=(2, 25), sats_per_plane_range=(2, 25))
HALF_STAGGER = STAR_FAMILIES["half-stagger"]


def numbers(designs: list[FoundDesign]) -> list[tuple[int, int]]:
    """Return the satellites and planes of each design."""
    return [(design.num_sats, design.num_planes) for design in designs]


def covers_at_some_step(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> bool:
    """Try the open angle of a Delta in steps of 0.5 degrees, or that of a Star in 200 steps."""
    first_deg, last_deg = layout.angle_ranges_deg.T
    return any(
        find_gap(layout.at(orbit_height_m, first_deg + share * (last_deg - first_deg)), zone).is_covered
        for share in np.linspace(0, 1, 181 if last_deg[2] > first_deg[2] else 201)
    )


@pytest.mark.parametrize(
    ("zone", "orbit_height_m", "family"),
    [
        (ZoneRequirement((40.0, 70.0), 10.0), 4000e3, DeltaFamily()),
        (ZoneRequirement((0.0, 20.0), 15.0), 5000e3, DeltaFamily()),
        (ZoneRequirement((0.0, 90.0), 10.0), 9000e3, DeltaFamily()),
        (ZoneRequirement((50.0, 60.0), 10.0), 3000e3, HALF_STAGGER),
        (ZoneRequirement((0.0, 90.0), 5.0), 5000e3, HALF_STAGGER),
    ],
)
def test_trying_every_layout_in_small_steps_finds_nothing_better(
    zone: ZoneRequirement, orbit_height_m: float, family: Family
) -> None:
    """Steps may miss a design that covers only between two of them, so they may find less, never more."""
    found = list(FamilySearch(zone, family).designs_at(orbit_height_m))
    assert found == unbeaten(found)
    assert all(check_exactly(design.design(), zone).is_covered for design in found)
    for size in range(1, found[-1].num_sats + 1):
        fewest_planes = min((one.num_planes for one in found if one.num_sats <= size), default=math.inf)
        for layout in layouts_of_size(size, family, fewest_planes - 1):
            assert not covers_at_some_step(zone, orbit_height_m, layout), layout


@pytest.mark.parametrize(
    ("name", "family"),
    [
        ("grid/every_inclination", PAPER_RANGES),
        ("elevation_limits/every_delta_20deg", DeltaFamily()),
        ("elevation_limits/smallest_star_20deg", HALF_STAGGER),
    ],
)
def test_the_stored_results_come_out_again(name: str, family: Family) -> None:
    """The smallest size, and the fewest planes that it takes. docs/performance.md has all 71 heights."""
    with open(EXPERIMENTS / f"{name}_layouts.csv", encoding="utf-8") as file:
        layouts = list(csv.DictReader(file))
    search = FamilySearch(PAPER_ZONE, family)
    for height_km in (1200, 1190, 1060, 1000):
        stored = [
            (int(row["num_sats"]), int(row["num_planes"]))
            for row in layouts
            if row["orbit_height_km"] == str(height_km)
        ]
        assert numbers([next(search.designs_at(height_km * 1e3))]) == [min(stored)]


def test_what_a_greater_height_settled_changes_nothing() -> None:
    search = FamilySearch(PAPER_ZONE, DeltaFamily())
    for height_m in (1200e3, 1150e3, 1100e3):
        after_others = list(search.designs_at(height_m))
        assert after_others == list(FamilySearch(PAPER_ZONE, DeltaFamily()).designs_at(height_m))


def test_the_number_of_processes_changes_nothing() -> None:
    alone = list(FamilySearch(PAPER_ZONE, DeltaFamily()).designs_at(1200e3))
    with parallel_map(2) as map_in_order:
        together = list(FamilySearch(PAPER_ZONE, DeltaFamily(), map_in_order, 16).designs_at(1200e3))
    assert alone == together
    assert numbers(alone) == [(42, 7), (48, 4), (63, 3)]


def test_a_limit_of_planes_is_kept_and_ends_a_search_that_is_in_vain() -> None:
    whole_earth = ZoneRequirement((0.0, 90.0), 30.0)
    search = FamilySearch(whole_earth, DeltaFamily(num_planes_range=(1, 5)))
    assert list(search.designs_at(550e3)) == []
    assert search.planes_that_never_cover == {1, 2, 3, 4, 5}
    limited = FamilySearch(PAPER_ZONE, DeltaFamily(num_planes_range=(1, 5)))
    assert numbers(list(limited.designs_at(1200e3))) == [(48, 4), (63, 3)]


def test_whether_any_layout_of_one_size_covers() -> None:
    search = FamilySearch(PAPER_ZONE, DeltaFamily())
    assert search.first_design_between(1200e3, 41, 41) is None
    assert search.first_design_between(1200e3, 42, 42).num_planes == 7


def test_better_angles_keep_the_numbers_and_are_proven() -> None:
    first = next(FamilySearch(PAPER_ZONE, DeltaFamily()).designs_at(1200e3))
    better = with_larger_margin(PAPER_ZONE, DeltaFamily(), first)
    assert numbers([better]) == numbers([first])
    assert better.margin_deg == pytest.approx(0.308, abs=0.011)  # the largest there is: 0.3081
    verdict = check_exactly(better.design(), PAPER_ZONE, 1e-4)
    assert verdict.margin_lower_bound_deg == better.margin_deg > first.margin_deg
    assert len(str(better.inclination_deg)) <= 5


def test_a_ring_above_the_equator_is_found_though_halving_never_reaches_it() -> None:
    zone = ZoneRequirement((0.0, 5.5), 20.0)
    first = next(FamilySearch(zone, DeltaFamily()).designs_at(1000e3))
    better = with_larger_margin(zone, DeltaFamily(), first)
    assert (better.num_sats, better.num_planes, better.inclination_deg) == (13, 1, 0.0)


def test_only_designs_that_none_beats_in_both_numbers_are_kept() -> None:
    one = FoundDesign(1000.0, "delta", 45, 9, 5, 5, 75.4, None, 0.2)
    more_margin = replace(one, kind="star", margin_deg=0.3)
    fewer_planes = replace(one, num_sats=52, num_planes=4, sats_per_plane=13)
    beaten = replace(one, num_sats=54, num_planes=6)
    assert unbeaten([beaten, fewer_planes, one, more_margin]) == [more_margin, fewer_planes]


def test_an_undecided_layout_is_reported_and_not_passed_over(monkeypatch: pytest.MonkeyPatch) -> None:
    from walkersim.synthesis.smallest import search as module

    decide = module._decide

    def doubtful(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> object:
        is_in_doubt = (layout.num_planes, layout.phasing) == (41, 3)
        return None if is_in_doubt else decide(zone, orbit_height_m, layout)

    monkeypatch.setattr(module, "_decide", doubtful)
    search = FamilySearch(PAPER_ZONE, DeltaFamily())
    assert next(search.designs_at(1200e3)).num_sats == 42
    assert [layout.num_planes for layout in search.undecided] == [41]
    assert search.smallest_above == 1  # so the next height asks again


TWO_IN_VIEW = replace(PAPER_ZONE, min_satellites_in_view=2)


def test_two_satellites_in_view_are_found_with_proof_and_nothing_smaller_in_steps() -> None:
    zone = ZoneRequirement((40.0, 70.0), 10.0, min_satellites_in_view=2)
    found = list(FamilySearch(zone, DeltaFamily()).designs_at(4000e3))
    assert all(check_exactly(design.design(), zone).is_covered for design in found)
    for size in range(1, found[0].num_sats):
        for layout in layouts_of_size(size, DeltaFamily()):
            assert not covers_at_some_step(zone, 4000e3, layout), layout


def test_two_satellites_in_view_take_no_more_than_the_grid_found() -> None:
    """`configs/double_coverage.toml` is that grid search."""
    found = next(FamilySearch(TWO_IN_VIEW, PAPER_RANGES).designs_at(1000e3))
    assert check_exactly(found.design(), TWO_IN_VIEW).is_covered
    grid = replace(load_config(CONFIGS / "double_coverage.toml"), min_num_sats=found.num_sats)
    of_grid = gridsearch(grid, 1000e3, num_threads=1).passing[0]
    assert found.num_sats <= of_grid["num_sats"]
