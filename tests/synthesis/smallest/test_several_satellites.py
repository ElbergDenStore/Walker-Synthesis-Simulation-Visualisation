"""At least k satellites in view: the search over open angles uses the number wherever it looks at a place.

The counts at 1000 km are those that a referee confirmed with separate code. An earlier version of the search
ignored the number and answered 56 for every k.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.certification.every_layout import search_every_layout
from walkersim.certification.exact_search import read_rows
from walkersim.config import SmallestSearchConfig, load_preset
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.synthesis.smallest.best_angles import LayoutResult, best_design, first_design
from walkersim.synthesis.smallest.command import find_smallest
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.lasting_gaps import LastingGaps
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, delta_layout
from walkersim.synthesis.smallest.quick_look import has_a_gap_at_every_inclination
from walkersim.synthesis.smallest.search import FamilySearch, with_larger_margin

PAPER = load_preset("regional_delta")


def region(number: int) -> ZoneRequirement:
    """Return the paper's region with at least so many satellites in view."""
    return ZoneRequirement(PAPER.latitude_range_deg, 20.0, min_satellites_in_view=number)


@pytest.mark.parametrize(
    ("number", "num_planes", "sats_per_plane", "phasing", "inclination_deg"),
    [(1, 4, 14, 2, 76.9), (2, 49, 2, 6, 74.011), (3, 143, 1, 66, 74.471)],
)
def test_the_smallest_deltas_are_those_of_the_referee(
    number: int, num_planes: int, sats_per_plane: int, phasing: int, inclination_deg: float
) -> None:
    design = Design("delta", 1000e3, inclination_deg, num_planes, sats_per_plane, phasing)
    assert check_exactly(design, region(number)).is_covered
    first = next(FamilySearch(region(number), DeltaFamily()).designs_at(1000e3))
    found = with_larger_margin(region(number), DeltaFamily(), first)  # 143 satellites cover with two phasings
    assert (found.num_planes, found.sats_per_plane, found.phasing) == (num_planes, sats_per_plane, phasing)
    assert check_exactly(found.design(), region(number)).is_covered


def test_certify_every_layout_answers_for_two_satellites(tmp_path: Path) -> None:
    config = replace(PAPER, orbit_heights_km=(1000.0,), min_satellites_in_view=2)
    search_every_layout(config, tmp_path / "two.csv", 1)
    (row,) = read_rows(tmp_path / "two.csv")
    assert (row["smallest_num_sats"], row["best_num_planes"], row["best_phasing"]) == ("98", "49", "6")
    assert float(row["best_margin_deg"]) == pytest.approx(0.0562, abs=1.1e-3)


def test_the_main_search_answers_for_the_number_in_the_configuration(tmp_path: Path) -> None:
    config = SmallestSearchConfig(
        kind="star",
        orbit_heights_km=(1000,),
        latitude_range_deg=(-83.6, -59.8),
        min_elevation_deg=20,
        min_satellites_in_view=2,
    )
    found = find_smallest(config, tmp_path, num_threads=1).smallest
    zone = ZoneRequirement((-83.6, -59.8), 20.0, min_satellites_in_view=2)
    assert found.num_sats == 104
    assert check_exactly(found.design(), zone).is_covered


def test_a_layout_that_covers_once_does_not_cover_twice() -> None:
    layout = delta_layout(4, 14, 2)
    assert first_design(region(1), 1000e3, layout).best is not None
    for search in (first_design, best_design):
        assert search(region(2), 1000e3, layout).best is None
    assert has_a_gap_at_every_inclination(region(2), 1000e3, layout)


@pytest.mark.parametrize("number", [2, 3])
@pytest.mark.parametrize("layout", [delta_layout(9, 8, 4), STAR_FAMILIES["near-polar"].layout(6, 11)])
def test_no_design_in_a_box_of_angles_has_a_larger_margin_than_the_gap_found_allows(
    number: int, layout: object
) -> None:
    random = np.random.default_rng(number)
    first_deg, last_deg = layout.angle_ranges_deg.T
    for size in (0.0003, 0.003, 0.03):
        middle_deg = first_deg + random.uniform(0.3, 0.9, 3) * (last_deg - first_deg)
        half_widths_deg = size * (last_deg - first_deg)
        gaps = LastingGaps(layout, 1000e3, region(number))
        gaps.look_for_gaps(middle_deg, half_widths_deg)
        limit_deg, _ = gaps.largest_margin_in_box(middle_deg, half_widths_deg)
        for direction in random.choice([-1.0, 1.0], (6, 3)):
            design = layout.at(1000e3, middle_deg + direction * half_widths_deg)
            assert check_exactly(design, region(number)).margin_lower_bound_deg <= limit_deg


def test_fewer_satellites_than_needed_never_cover() -> None:
    assert first_design(region(3), 8000e3, delta_layout(2, 1, 0)).best is None


def test_a_negative_margin_cannot_be_stored_as_covering() -> None:
    design = Design("delta", 1000e3, 76.9, 4, 14, 2)
    with pytest.raises(ArithmeticError, match="given as covering with a margin of -6.6"):
        LayoutResult(design, -6.6, 1)
    with pytest.raises(ArithmeticError, match="cannot have a margin of -6.6"):
        FoundDesign(1000.0, "delta", 56, 4, 14, 2, 76.9, None, -6.6)
