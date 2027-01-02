"""What a search claims when two kinds are compared, when a layout cannot be decided, and before it is over.

The first three questions are those with which a referee found claims that were not true.
"""

import csv
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from walkersim.config import SmallestSearchConfig, load_preset, save_config
from walkersim.exact_coverage.exact_check import Design, ExactVerdict, ZoneRequirement, check_exactly
from walkersim.synthesis.smallest import best_angles, command, search
from walkersim.synthesis.smallest.best_angles import LayoutResult, UndecidedError, first_design
from walkersim.synthesis.smallest.command import family_of, find_smallest
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout, unbeaten
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, DeltaLayout, Layout, delta_layout
from walkersim.synthesis.smallest.meaning import meaning
from walkersim.synthesis.smallest.report import first_answer, tables
from walkersim.synthesis.smallest.result_files import zone_of
from walkersim.synthesis.smallest.search import FamilySearch
from walkersim.synthesis.smallest.search_result import (
    FEWER_UNDECIDED,
    NONE_FOUND,
    NONE_FOUND_SOME_UNDECIDED,
    NONE_SO_FAR,
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    HeightResult,
    KindResult,
    SmallestSearchResult,
    not_searched_yet,
)

GREENLAND = load_preset("greenland")
STEEP_ORBITS = SmallestSearchConfig(
    kind="both",
    orbit_heights_km=(1931,),
    latitude_range_deg=(38.1, 39.1),
    min_elevation_deg=20,
    min_satellites_in_view=2,
    inclination_range_deg=(75, 90),
)
EQUATORIAL = ZoneRequirement((9.14, 30.25), 5.0, min_satellites_in_view=4)


def numbers(designs: list[FoundDesign]) -> list[tuple[int, int, str]]:
    return [(design.num_sats, design.num_planes, design.kind) for design in designs]


def doubt(monkeypatch: pytest.MonkeyPatch, *layouts: tuple[int, int]) -> None:
    """Make Deltas, given as planes and satellites per plane, impossible to decide; every layout if none is
    given."""

    def decide(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
        is_chosen = isinstance(layout, DeltaLayout) and (layout.num_planes, layout.sats_per_plane) in layouts
        if is_chosen or not layouts:
            raise UndecidedError("made undecided by the test")
        return first_design(zone, orbit_height_m, layout)

    monkeypatch.setattr(search, "first_design", decide)


def test_a_line_of_one_kind_is_not_beaten_by_a_design_of_the_other(tmp_path: Path) -> None:
    """The table once ended with a Star of 138 satellites in 3 planes, though a Delta takes 135."""
    better = Design("delta", 1931e3, 89.94, num_planes=3, sats_per_plane=45, phasing=0)
    assert check_exactly(better, zone_of(STEEP_ORBITS)).is_covered
    found = find_smallest(STEEP_ORBITS, tmp_path, num_threads=1)
    (height,) = found.heights
    assert not any(design.num_planes >= 3 and design.num_sats > 135 for design in height.designs)
    assert height.smallest.num_sats == 65 and height.complete_up_to == 130
    text = tables(found)
    assert "The choice is complete up to 130 satellites." in text
    assert (
        "With 3 planes none of those searched with up to 130 satellites covers. Larger ones were not all "
        "searched." in text
    )


@pytest.mark.parametrize(
    ("latitude_range_deg", "min_elevation_deg", "orbit_height_km"),
    [((50, 60), 10, 3000), ((0, 90), 5, 5000), ((40, 70), 10, 4000), ((75, 90), 20, 1000)],
)
def test_the_choice_of_two_kinds_is_that_of_both_searched_much_further(
    latitude_range_deg: tuple[float, float],
    min_elevation_deg: float,
    orbit_height_km: float,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = SmallestSearchConfig(
        kind="both",
        orbit_heights_km=(orbit_height_km,),
        latitude_range_deg=latitude_range_deg,
        min_elevation_deg=min_elevation_deg,
    )
    (height,) = find_smallest(config, tmp_path, num_threads=1).heights
    monkeypatch.setattr(search, "LARGEST_SIZE_IN_TRADE", 6)
    further = unbeaten(
        design
        for kind in config.kinds
        for design in FamilySearch(zone_of(config), family_of(config, kind)).designs_at(orbit_height_km * 1e3)
    )
    up_to = height.complete_up_to
    assert up_to >= 2 * height.smallest.num_sats
    # Of a Delta and a Star with equal numbers, the one with the larger margin is shown, so kinds may differ.
    within = [(design.num_sats, design.num_planes) for design in further if design.num_sats <= up_to]
    assert [(design.num_sats, design.num_planes) for design in height.designs] == within


def test_planes_given_up_are_named_though_fewer_planes_cover(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The Delta of 57 satellites in 3 planes is then not found. The table once said nothing about that."""
    doubt(monkeypatch, (3, 17))
    found = find_smallest(GREENLAND, tmp_path, num_threads=1)
    (height,) = found.heights
    assert numbers(height.designs)[-3:] == [(52, 4, "delta"), (66, 3, "star"), (68, 2, "delta")]
    assert height.undecided == [("delta", UndecidedLayout(3, 17, 0))]
    text = tables(found)
    assert "The choice is complete at any number of satellites. Both hold but for these exceptions:" in text
    assert "Too close to call: 51 satellites in 3 planes (Walker Delta)." in text
    assert "Larger Walker Deltas in 3 planes were then not searched." in text
    assert (
        height.answer_is == THE_SMALLEST
    )  # 45 are not in doubt, only the lines with 3 planes or more after it
    with open(tmp_path / "designs.csv", encoding="utf-8") as file:
        deltas = [row for row in csv.DictReader(file) if row["kind"] == "delta"]
    said = {row["num_sats"]: row["fewest_of_its_kind"] for row in deltas}
    assert said == {"45": "proven", "48": "proven", "49": "proven", "52": "undecided", "68": "proven"}


def test_a_smaller_undecided_layout_is_named_with_the_first_number(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    doubt(monkeypatch, (4, 11))
    with caplog.at_level("INFO", logger="walkersim"):
        found = find_smallest(replace(GREENLAND, kind="delta"), tmp_path, num_threads=1)
    first_line = next(message for message in caplog.messages if "are enough" in message)
    assert (
        "45 satellites are enough as a Walker Delta, in 9 planes. Whether fewer are could not" in first_line
    )
    assert "44 satellites in 4 planes" in first_line and "no smaller" not in first_line
    assert found.answer_is == FEWER_UNDECIDED
    assert json.loads((tmp_path / "answer.json").read_text())["answer_is"] == "enough, fewer undecided"
    said = meaning(found)
    assert "At 1000 km, it could not be decided whether fewer than 45 are enough, for 4 layouts." in said
    assert "Every other design of those searched with fewer than 45 satellites has a gap." in said
    assert "Every design of those searched" not in said
    assert "fewest satellites found" in tables(found)


def test_nothing_found_is_not_nothing_covers_if_layouts_are_undecided(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    doubt(monkeypatch)
    monkeypatch.setattr(search, "LARGEST_SIZE", 1.1)
    with caplog.at_level("INFO", logger="walkersim"):
        found = find_smallest(GREENLAND, tmp_path, num_threads=1)
    assert found.smallest is None and found.answer_is == NONE_FOUND_SOME_UNDECIDED
    assert "no Walker Delta was found that covers" in caplog.text and "could not be decided" in caplog.text
    assert not re.search("no Walker Delta (of those searched )?covers", caplog.text)
    assert meaning(found) == "Nothing was found that covers the region, but not everything could be decided."
    assert "Too close to call: " in tables(found)
    assert json.loads((tmp_path / "answer.json").read_text()) == {"answer_is": NONE_FOUND_SOME_UNDECIDED}


def test_several_heights_name_the_one_with_an_undecided_layout(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    doubt(monkeypatch, (3, 19))
    config = replace(GREENLAND, kind="delta", orbit_heights_km=(1000, 1200))
    text = tables(find_smallest(config, tmp_path, num_threads=1))
    assert "for its number of planes or fewer, but for the exceptions below." in text
    assert "At 1000 km: Too close to call: 57 satellites in 3 planes (Walker Delta)." in text
    assert "At 1200 km:" not in text


def test_planes_given_up_do_not_depend_on_how_many_layouts_are_handed_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doubt(monkeypatch, (3, 19))
    zone = zone_of(GREENLAND)
    one_by_one = list(FamilySearch(zone, DeltaFamily()).designs_at(1000e3))
    many_at_once = list(FamilySearch(zone, DeltaFamily(), layouts_at_once=64).designs_at(1000e3))
    assert one_by_one == many_at_once


def test_a_control_check_without_a_decision_contradicts_nothing(caplog: pytest.LogCaptureFixture) -> None:
    """The fourth satellite stands 0.0007 degrees too low there, which the exact check does not find."""
    with caplog.at_level("DEBUG", logger="walkersim"):
        result = first_design(EQUATORIAL, 1500e3, delta_layout(1, 84, 0, (0.0, 0.0)))
    assert result.best is None
    (record,) = [message for message in caplog.messages if "did not come to a clear answer" in message]
    assert "at the latitude 30.2500 degrees" in record and "stands at 4.99" in record


@pytest.mark.parametrize("min_elevation_deg", [0.0, 0.5, 20.0, 45.0, 62.0, 85.0])
@pytest.mark.parametrize("layout", [delta_layout(3, 4, 1), STAR_FAMILIES["half-stagger"].layout(3, 4)])
@pytest.mark.parametrize("lowest_margin_deg", [1e-9, -1e-9])  # undecided, and a gap that rounding may close
def test_the_control_check_may_stay_open_at_any_elevation(
    min_elevation_deg: float, layout: Layout, lowest_margin_deg: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    def without_an_answer(design: Design, zone: ZoneRequirement, tolerance_deg: float = 1e-3) -> ExactVerdict:
        verdict = check_exactly(design, zone, tolerance_deg)
        return replace(verdict, lowest_margin_deg=lowest_margin_deg, margin_lower_bound_deg=-0.01)

    monkeypatch.setattr(best_angles, "find_gap", without_an_answer)
    monkeypatch.setattr(best_angles, "is_confirmed_by_simulation", lambda *arguments: False)
    zone = ZoneRequirement((50.0, 60.0), min_elevation_deg)
    assert first_design(zone, 1000e3, layout).best is None


def test_a_shallow_rim_does_not_hide_the_deep_part_of_a_gap() -> None:
    """It was undecided: the exact check stopped at a gap ten times shallower than the deepest one."""
    paper = ZoneRequirement((54.58, 83.67), 16.43)
    assert first_design(paper, 1000e3, delta_layout(4, 12, 2)).best is None


def test_a_failed_check_of_the_program_ends_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A design that is ruled out and covers all the same is a contradiction, and no answer is given."""
    everything_has_a_gap = lambda *arguments: True  # noqa: E731
    monkeypatch.setattr(best_angles, "has_a_gap_at_every_inclination", everything_has_a_gap)
    wide = SmallestSearchConfig(
        kind="delta", orbit_heights_km=(9000,), latitude_range_deg=(0, 10), min_elevation_deg=5
    )
    save_config(wide, tmp_path / "wide.toml")
    arguments = [str(tmp_path / "wide.toml"), "--output", str(tmp_path / "out"), "--threads", "1"]
    assert command.main(arguments) == 1
    assert "was ruled out, but no gap is found in it" in capsys.readouterr().err


def test_a_kind_that_never_comes_near_the_region_leaves_the_other_one_in_full(tmp_path: Path) -> None:
    """No Delta of at most 10 degrees is ever seen from Greenland."""
    config = replace(GREENLAND, inclination_range_deg=(0, 10))
    found = find_smallest(config, tmp_path, num_threads=1)
    (height,) = found.heights
    assert numbers(height.designs) == [(52, 4, "star"), (66, 3, "star")]
    assert height.answer_is == THE_SMALLEST
    text = tables(found)
    assert (
        "Walker Delta alone: none of those searched covers (no such orbit comes near enough to every "
        "latitude)." in text
    )
    assert "With 1 or 2 planes none of those searched covers, however many satellites they hold." in text


def kind_result(kind: str, num_sats: int | None, searched_to: int) -> KindResult:
    """Return a result with one design of one plane, or none."""
    designs = ()
    if num_sats is not None:
        designs = (FoundDesign(1000.0, kind, num_sats, 1, num_sats, 0, 90.0, None, 0.1),)
    return KindResult(
        kind,
        designs,
        lower_bound=1,
        searched_to=searched_to,
        planes_that_never_cover=(),
        undecided_layouts=(),
        num_layouts=0,
        search_time_s=1.0,
        is_finished=True,
        is_complete_at_any_size=False,
    )


def test_the_first_number_is_not_called_the_smallest_before_all_is_searched() -> None:
    config = replace(GREENLAND, orbit_heights_km=(1000, 1100))
    delta, star = kind_result("delta", 68, 136), kind_result("star", 60, 120)
    line = first_answer(1000, delta, come_next=["star"])
    assert "Walker Stars come next, and may need fewer." in line
    height = HeightResult(1000.0, (delta, star), True, {})
    assert (height.answer_is, height.smallest.num_sats) == (THE_SMALLEST, 60)
    half = SmallestSearchResult(Path(), config, (height,))
    assert half.answer_is == SMALLEST_SO_FAR
    both = replace(half, heights=(height, replace(height, orbit_height_km=1100.0)))
    assert both.answer_is == THE_SMALLEST


def test_a_search_that_was_stopped_shows_what_covers_and_claims_no_more() -> None:
    stars = kind_result("star", 510, 1020)
    fewer_planes = replace(stars.designs[0], num_sats=540)
    stars = replace(
        stars, designs=(replace(stars.designs[0], num_planes=2, plane_spacing_deg=90.0), fewer_planes)
    )
    deltas = replace(kind_result("delta", None, 300), is_finished=False)
    height = HeightResult(1000.0, (stars, deltas), False, {})
    assert height.answer_is == SMALLEST_SO_FAR
    assert numbers(height.designs) == [(510, 2, "star"), (540, 1, "star")]
    text = tables(SmallestSearchResult(Path(), GREENLAND, (height,)))
    assert "Every line covers. Whether it is the fewest for its number of planes is open." in text
    past_the_smallest = replace(height, kinds=(stars, replace(deltas, searched_to=509)))
    assert past_the_smallest.answer_is == THE_SMALLEST


def test_a_kind_that_was_not_searched_far_enough_leaves_the_number_open() -> None:
    delta, star = kind_result("delta", None, 50), kind_result("star", 60, 120)
    height = HeightResult(1000.0, (delta, star), True, {})
    assert height.answer_is == SMALLEST_SO_FAR
    found = SmallestSearchResult(Path(), GREENLAND, (height,))
    assert "none is proven to be the fewest" in tables(found)
    assert "Walker Deltas were searched only up to 50 satellites, so fewer than 60 may be enough" in meaning(
        found
    )
    nothing = HeightResult(1000.0, (delta,), True, {})
    assert nothing.answer_is == NONE_FOUND


def test_planes_on_top_of_each_other_are_no_star(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With the single plane undecided, two planes without a distance between them were once the answer, and
    the search ended with a division by zero."""
    undecided = {("delta", 3, 1), ("delta", 4, 2), ("delta", 6, 2), ("delta", 2, 6), ("delta", 1, 6)}
    undecided.add(("star", 1, 6))

    def decide(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
        kind = "delta" if isinstance(layout, DeltaLayout) else "star"
        if (kind, layout.num_planes, layout.sats_per_plane) in undecided:
            raise UndecidedError("made undecided by the test")
        return first_design(zone, orbit_height_m, layout)

    monkeypatch.setattr(search, "first_design", decide)
    config = SmallestSearchConfig(
        kind="both", orbit_heights_km=(1254,), latitude_range_deg=(-76.8, -76.3), min_elevation_deg=0
    )
    (height,) = find_smallest(config, tmp_path, num_threads=1).heights
    designs = [design for kind in height.kinds for design in kind.designs]
    assert designs and all(design.num_planes == 1 or design.plane_spacing_deg != 0 for design in designs)
    for design in designs:
        design.constellation()


def test_a_star_is_not_rounded_out_of_its_range() -> None:
    layout = STAR_FAMILIES["half-stagger"].layout(14, 5)  # its planes are at most 13.846154 degrees apart
    widest_deg = layout.spacing_range_deg[1]
    assert layout.rounded([widest_deg, 36.0, 90.0], 2)[0] == widest_deg
    assert layout.rounded([0.004, 36.0, 90.0], 2)[0] == 0.004
    assert layout.rounded([12.3456, 36.0, 90.0], 2)[0] == 12.35


def test_a_search_stopped_before_it_found_anything_says_so() -> None:
    """It said "At 1000 km that holds for up to 0 satellites", and that none of those searched covers."""
    nothing = tuple(not_searched_yet(kind) for kind in ("star", "delta"))
    both = replace(GREENLAND, kind="both")
    begun = SmallestSearchResult(Path(), both, (HeightResult(1000.0, nothing, False, {}),))
    assert begun.answer_is == NONE_SO_FAR
    assert meaning(begun) == (
        "No constellation was found that covers the region.\nThe search was stopped before its end.\n"
        "1000 km, Walker Star: not searched.\n"
        "1000 km, Walker Delta: not searched."
    )
    assert meaning(replace(begun, heights=())).endswith("\n1 orbit height was not searched.")
    partly = replace(nothing[0], searched_to=43)
    partly = replace(begun, heights=(HeightResult(1000.0, (partly, nothing[1]), False, {}),))
    assert "1000 km, Walker Star: none of those searched with up to 43 satellites covers." in meaning(partly)


def test_a_stopped_search_does_not_deny_what_was_undecided() -> None:
    star = replace(
        not_searched_yet("star"), searched_to=43, undecided_layouts=(UndecidedLayout(4, 10, None),)
    )
    search = SmallestSearchResult(Path(), GREENLAND, (HeightResult(1000.0, (star,), False, {}),))
    said = meaning(search)
    assert (
        "1000 km, Walker Star: with up to 43 satellites, none was found that covers, but some are too close "
        "to call. More were not tried." in said
    )


@pytest.mark.parametrize(("never_cover", "label"), [((1,), "fewest planes"), ((), "fewest planes found")])
def test_the_fewest_planes_are_called_so_only_if_fewer_never_cover(
    never_cover: tuple[int, ...], label: str
) -> None:
    """One plane with more than 120 satellites, where the search ended, may still cover."""
    designs = tuple(
        FoundDesign(1000.0, "delta", num_sats, planes, num_sats // planes, 0, 75.0, None, 0.1)
        for num_sats, planes in ((60, 4), (80, 2))
    )
    kind = replace(kind_result("delta", None, 120), designs=designs, planes_that_never_cover=never_cover)
    height = HeightResult(1000.0, (kind,), True, {})
    last_line = tables(SmallestSearchResult(Path(), GREENLAND, (height,))).splitlines()[5]
    assert last_line.endswith(f"   {label}")
