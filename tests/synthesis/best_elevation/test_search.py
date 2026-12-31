"""The best elevation of so many satellites, against brute force, the exact check and the main search."""

from dataclasses import replace

import numpy as np
import pytest

from tests.exact_coverage.several_satellites import Delta, lowest_elevation
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.synthesis.best_elevation.search import ElevationAnswer, best_elevations, one_step_above, rated
from walkersim.synthesis.parallel import parallel_map
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily
from walkersim.synthesis.smallest.search import FamilySearch

NORWAY = ZoneRequirement((58.0, 71.2), min_elevation_deg=0.0)
HALF_STAGGER = STAR_FAMILIES["half-stagger"]
BRUTE_FORCE_ERROR_deg = 0.01
"""How far the lowest elevation that the brute force meets may be above the true one."""


def assert_both_sides_are_a_step_apart(answer: ElevationAnswer) -> None:
    """Check that nothing was undecided: every limit is one step above the design with as many planes."""
    limits = [(limit.num_planes, limit.elevation_deg) for limit in answer.limits if limit.num_planes > 0]
    assert limits == [
        (rated.design.num_planes, one_step_above(rated.min_elevation_deg)) for rated in answer.designs
    ]


def every_delta(num_sats: int, rank: int, inclinations_deg: np.ndarray, orbit_height_m: float) -> list[Delta]:
    """Return every Walker Delta with at most so many satellites and at least `rank`, at some inclinations."""
    return [
        Delta(orbit_height_m, inclination_deg, num_planes, sats_per_plane, phasing)
        for num_planes in range(1, num_sats + 1)
        for sats_per_plane in range(1, num_sats // num_planes + 1)
        if num_planes * sats_per_plane >= rank
        for phasing in range(num_planes)
        for inclination_deg in inclinations_deg.tolist()
    ]


@pytest.mark.parametrize(
    ("band_deg", "orbit_height_m", "num_sats", "rank"),
    [((50.0, 80.0), 8000e3, 7, 1), ((0.0, 25.0), 10_000e3, 7, 1), ((-90.0, 90.0), 20_000e3, 8, 2)],
)
def test_brute_force_finds_nothing_better(
    band_deg: tuple[float, float], orbit_height_m: float, num_sats: int, rank: int
) -> None:
    zone = ZoneRequirement(band_deg, 0.0, min_satellites_in_view=rank)
    answer = best_elevations(zone, orbit_height_m, DeltaFamily(), num_sats)
    assert_both_sides_are_a_step_apart(answer)

    for found in answer.designs:
        design = found.design
        same = Delta(
            orbit_height_m,
            design.inclination_deg,
            design.num_planes,
            design.sats_per_plane,
            int(design.phasing),
        )
        met_deg, _ = lowest_elevation(same, band_deg, rank)
        assert found.min_elevation_deg <= met_deg < found.min_elevation_deg + 0.01 + BRUTE_FORCE_ERROR_deg

    # A few points can only rule a design out. Whatever they leave is looked at closely.
    random, num_close = np.random.default_rng(1), 0
    first, last = np.radians([[band_deg[0], 0, 0], [band_deg[1], 360, 360]])
    points = random.uniform(first, last, (1000, 3))
    for delta in every_delta(num_sats, rank, np.arange(0.0, 90.1, 3.0), orbit_height_m):
        allowed = [d for d in answer.designs if d.design.num_planes <= delta.num_planes]
        best_deg = one_step_above(allowed[-1].min_elevation_deg) if allowed else 0.0
        if np.degrees(delta.elevation_of_rank(points, rank).min()) >= best_deg:
            num_close += 1
            assert lowest_elevation(delta, band_deg, rank)[0] < best_deg + BRUTE_FORCE_ERROR_deg, delta
    assert num_close < 300  # so that the points above did most of the work


def test_no_star_with_another_spacing_is_better() -> None:
    answer = best_elevations(NORWAY, 1200e3, HALF_STAGGER, num_sats=30)
    best = answer.best
    above = replace(NORWAY, min_elevation_deg=one_step_above(best.min_elevation_deg))
    for num_planes in (2, 3, 4, 5):
        layout = HALF_STAGGER.layout(num_planes, 30 // num_planes)
        for angles_deg in np.linspace(*layout.angle_ranges_deg.T, 20):
            assert not check_exactly(layout.at(1200e3, angles_deg), above).is_covered


def test_every_design_guarantees_its_elevation_and_no_hundredth_more() -> None:
    answer = best_elevations(NORWAY, 1200e3, DeltaFamily(), num_sats=40)
    elevations = [found.min_elevation_deg for found in answer.designs]
    planes = [found.design.num_planes for found in answer.designs]
    assert elevations == sorted(set(elevations)) and planes == sorted(set(planes)) and len(planes) > 1
    for found in answer.designs:
        design = found.design.design()
        at_its_own = replace(NORWAY, min_elevation_deg=found.min_elevation_deg)
        above = replace(NORWAY, min_elevation_deg=one_step_above(found.min_elevation_deg))
        assert check_exactly(design, at_its_own).is_covered
        assert check_exactly(design, above).has_gap


@pytest.mark.parametrize("rank", [1, 2])
def test_it_agrees_with_the_main_search(rank: int) -> None:
    at_horizon = replace(NORWAY, min_satellites_in_view=rank)
    at_twenty = replace(at_horizon, min_elevation_deg=20.0)
    smallest, *fewer_planes = FamilySearch(at_twenty, DeltaFamily()).designs_at(1200e3)

    enough = best_elevations(at_horizon, 1200e3, DeltaFamily(), smallest.num_sats)
    assert enough.best.min_elevation_deg >= 20
    too_few = best_elevations(at_horizon, 1200e3, DeltaFamily(), smallest.num_sats - 1)
    assert too_few.best.min_elevation_deg < 20

    for design in fewer_planes[-1:]:
        family = DeltaFamily(num_planes_range=(1, design.num_planes))
        assert best_elevations(at_horizon, 1200e3, family, design.num_sats).best.min_elevation_deg >= 20
        assert best_elevations(at_horizon, 1200e3, family, design.num_sats - 1).best.min_elevation_deg < 20


def test_exactly_so_many_satellites_do_no_better_than_at_most_so_many() -> None:
    at_most = best_elevations(NORWAY, 1200e3, DeltaFamily(), 38)
    exactly = best_elevations(NORWAY, 1200e3, DeltaFamily(), 38, uses_all=True)
    assert at_most.best.design.num_sats < 38
    assert {found.design.num_sats for found in exactly.designs} == {38}
    assert exactly.best.min_elevation_deg < at_most.best.min_elevation_deg


def test_the_number_of_processors_does_not_change_the_answer() -> None:
    alone = best_elevations(NORWAY, 1200e3, DeltaFamily(), 30)
    with parallel_map(2) as map_in_order:
        assert best_elevations(NORWAY, 1200e3, DeltaFamily(), 30, map_in_order) == alone


def test_too_few_satellites_have_no_elevation() -> None:
    assert best_elevations(NORWAY, 1200e3, DeltaFamily(), 4).best is None


def test_a_rated_design_uses_up_its_margin() -> None:
    design = Design("delta", 1000e3, 76.92, 4, 14, 2)
    for limit_deg in (0.0, 12.34, 20.0, 20.39):
        zone = ZoneRequirement((54.58, 83.67), limit_deg)
        margin_deg = check_exactly(design, zone, 1e-4).margin_lower_bound_deg
        assert rated(design, zone, margin_deg).min_elevation_deg == 20.39


def test_where_the_main_search_is_undecided_the_two_sides_are_further_apart() -> None:
    """Over the equator the best is a ring right above it, all of whose worst places are equally bad."""
    zone = ZoneRequirement((0.0, 5.5), 0.0)
    answer = best_elevations(zone, 1000e3, DeltaFamily(), 20)
    best_deg, none_deg = answer.best.min_elevation_deg, answer.none_reaches_deg()
    assert answer.best.design.num_planes == 1
    assert one_step_above(best_deg) < none_deg <= best_deg + 0.1
    ring = Delta(1000e3, 0.0, 1, 20, 0)
    assert best_deg <= lowest_elevation(ring, (0.0, 5.5), 1)[0] < none_deg
