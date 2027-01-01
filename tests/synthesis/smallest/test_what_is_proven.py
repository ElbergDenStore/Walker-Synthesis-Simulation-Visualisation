"""Each property of a result that says "proven", and each that a sentence rests on, asked of results built by
hand: where it holds, where it must say no, and without any design."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from tests.synthesis.smallest.by_hand import QUESTION, height, kind, search
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.synthesis.smallest.command import find_smallest, main
from walkersim.synthesis.smallest.kind_result import not_searched_yet
from walkersim.synthesis.smallest.lower_orbits import LOWER_BY_m, margin_lost_deg
from walkersim.synthesis.smallest.meaning import meaning
from walkersim.synthesis.smallest.report import first_answer, tables
from walkersim.synthesis.smallest.result_files import read_height, read_search, write_height, zone_of
from walkersim.synthesis.smallest.search_result import (
    FEWER_UNDECIDED,
    NONE_FOUND,
    NONE_FOUND_SOME_UNDECIDED,
    NONE_SO_FAR,
    SMALLEST_SO_FAR,
    THE_SMALLEST,
    FewerPlanes,
)

ROOT = Path(__file__).parents[3]
FOUND = height(kind("delta", (45, 9), (52, 4), to=90))
NOTHING = height(kind("delta", to=100))
IN_DOUBT = height(kind("delta", (45, 9), (52, 4), to=90, undecided=[(44, 4)]))
STOPPED = height(kind("delta", (45, 9), to=60, is_finished=False))
NOT_AS_FAR = height(kind("delta", to=30), kind("star", (60, 4), to=120))


@pytest.mark.parametrize(
    ("result", "answer_is"),
    [
        (FOUND, THE_SMALLEST),
        (STOPPED, THE_SMALLEST),
        (IN_DOUBT, FEWER_UNDECIDED),
        (NOT_AS_FAR, SMALLEST_SO_FAR),
        (NOTHING, NONE_FOUND),
        (height(kind("delta", to=100, undecided=[(30, 3)])), NONE_FOUND_SOME_UNDECIDED),
        (height(kind("delta", to=30, is_finished=False)), NONE_SO_FAR),
    ],
)
def test_the_answer_of_a_height_and_of_a_search_of_it_alone(result: object, answer_is: str) -> None:
    assert result.answer_is == answer_is and search(result).answer_is == answer_is


def test_every_line_is_the_fewest_only_if_all_was_searched_and_decided() -> None:
    assert FOUND.every_line_is_fewest
    for doubtful in (IN_DOUBT, STOPPED, NOT_AS_FAR, NOTHING):
        assert not doubtful.every_line_is_fewest


def test_fewer_planes_never_cover_only_if_each_number_of_them_is_proven() -> None:
    assert height(kind("delta", (45, 3), to=90, never=(1, 2))).fewer_planes_never_cover
    assert height(kind("delta", (45, 1), to=90)).fewer_planes_never_cover
    assert not height(kind("delta", (45, 3), to=90, never=(1,))).fewer_planes_never_cover
    assert not height(
        kind("delta", (45, 3), to=90, never=(1, 2)), kind("star", to=90, never=(1,))
    ).fewer_planes_never_cover
    assert not NOTHING.fewer_planes_never_cover


def test_a_kind_never_covers_only_if_nothing_is_undecided_at_any_size() -> None:
    assert kind("delta", to=20, at_any_size=True).never_covers
    assert replace(kind("delta", to=0), lower_bound=None).never_covers
    assert not kind("delta", to=20).never_covers
    assert not kind("delta", (18, 3), to=20, at_any_size=True).never_covers
    in_doubt = kind("delta", to=20, at_any_size=True, undecided=[(20, 2)])
    assert not in_doubt.never_covers
    assert "however many" not in first_answer(1000, in_doubt)
    assert height(kind("delta", to=20, at_any_size=True)).never_covers
    assert not height(kind("delta", to=20, at_any_size=True), kind("star", to=20)).never_covers


def test_a_design_of_a_kind_is_the_fewest_only_if_no_smaller_layout_could_replace_it() -> None:
    both = kind("delta", (45, 9), (52, 4), to=90, undecided=[(48, 4)])
    assert [both.is_proven_fewest(design) for design in both.designs] == [True, False]


def test_what_is_known_of_fewer_planes() -> None:
    known = height(kind("delta", (45, 5), to=90, never=(1,), undecided=[(46, 2)]))
    assert known.fewer_planes == FewerPlanes(never_cover=(1,), undecided=(2,), not_enough=(3, 4))
    assert NOTHING.fewer_planes == FewerPlanes((), (), ())


def test_a_larger_design_that_is_known_is_not_denied() -> None:
    """Up to 130 satellites nothing with 3 planes covers, but a Star of 141 does."""
    found = height(
        kind("delta", (65, 5), (100, 4), to=130, never=(1, 2)),
        kind("star", (141, 3), to=141, never=(1, 2)),
    )
    assert found.fewer_planes.not_enough == (3,)
    text = tables(search(found))
    assert "up to 130 satellites covers. Larger ones were not all searched." in text
    assert "More were not tried" not in text


def test_the_whole_trade_is_searched_to_twice_the_smallest_size() -> None:
    assert FOUND.is_whole_trade
    assert not height(kind("delta", (45, 9), to=89)).is_whole_trade
    assert not NOTHING.is_whole_trade


def test_undecided_layouts_are_told_apart_by_when_the_search_met_them() -> None:
    """The one with as many satellites as the smallest design was met before it, in fewer planes."""
    known = kind("delta", (45, 9), to=90, undecided=[(44, 4), (45, 3), (46, 2)])
    assert [layout.num_sats for layout in known.undecided_before_smallest] == [44, 45]
    assert known.undecided_planes == {2}
    assert [layout.num_sats for layout in known.undecided_below(45)] == [44]
    nothing = replace(known, designs=())
    assert len(nothing.undecided_before_smallest) == 3 and nothing.undecided_planes == set()


def test_a_kind_is_searched_below_a_size() -> None:
    known = kind("delta", to=44)
    assert known.is_searched_below(45) and not known.is_searched_below(46)
    assert known.has_begun and not not_searched_yet("delta").has_begun


def test_far_fewer_planes_for_a_few_more_satellites() -> None:
    bargain = height(kind("delta", (482, 241), (483, 23), (504, 21), to=964))
    assert bargain.with_far_fewer_planes.num_planes == 23
    assert FOUND.with_far_fewer_planes is None  # 16 % more satellites
    assert height(kind("delta", (100, 9), (102, 5), to=200)).with_far_fewer_planes is None  # not half
    assert NOTHING.with_far_fewer_planes is None


def test_several_heights_name_the_one_without_a_design_where_a_layout_is_undecided() -> None:
    """It said "Every smaller design of those searched has a gap" below "Too close to call"."""
    found = search(
        height(kind("delta", to=400, undecided=[(30, 3)]), kind("star", to=400)),
        height(kind("delta", (45, 9), to=90), kind("star", (52, 4), to=90), height_km=1200.0),
    )
    assert found.answer_is == FEWER_UNDECIDED
    said = meaning(found)
    assert "At 1000 km, it could not be decided whether fewer than 45 are enough, for 1 layout." in said
    assert "Every other design of those searched with fewer than 45 satellites, at any of the orbit" in said
    assert "Every design of those" not in said and "Every smaller design" not in said
    table = tables(found)
    assert "At 1000 km: none was found, but not everything could be decided." in table
    assert "At 1000 km: Too close to call: 30 satellites in 3 planes" in table


def test_several_heights_name_the_one_without_a_design_that_was_not_searched_as_far() -> None:
    found = search(
        height(kind("delta", to=30), kind("star", to=30)),
        height(kind("delta", (45, 9), to=90), height_km=1200.0),
    )
    assert found.answer_is == SMALLEST_SO_FAR
    said = meaning(found)
    assert "At 1000 km, Walker Deltas were searched only up to 30 satellites" in said
    assert "has a gap" not in said
    assert "At 1000 km: none of those searched with up to 30 satellites covers." in tables(found)


def test_a_number_of_one_height_that_is_not_proven_is_an_exception_with_a_reason() -> None:
    """It said "but for the exceptions below", and nothing followed."""
    found = search(NOT_AS_FAR, height(kind("delta", (45, 9), to=90), height_km=1200.0))
    table = tables(found)
    assert "but for the exceptions below." in table
    assert "At 1000 km: not proven to be the fewest: one kind was not searched as far." in table


def test_a_proven_answer_of_several_heights_says_so() -> None:
    found = search(NOTHING, height(kind("delta", (45, 9), to=90), height_km=1200.0))
    assert found.answer_is == THE_SMALLEST
    said = meaning(found)
    assert (
        "Every design of those searched with fewer than 45 satellites, at any of the orbit heights, has"
        in said
    )


@pytest.mark.parametrize("missing", ["undecided_layouts", "is_finished", "is_complete_at_any_size"])
def test_a_stored_result_without_a_field_is_not_read_as_proven(
    tmp_path: Path, missing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "heights").mkdir()
    write_height(tmp_path, IN_DOUBT)
    (path,) = (tmp_path / "heights").iterdir()
    assert read_height(path) == IN_DOUBT
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert "num_undecided" not in stored["kinds"][0]  # which the layouts say
    del stored["kinds"][0][missing]
    path.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(
        ValueError, match=f"1000km.json does not say {missing}.*walkersim synthesize numerical"
    ):
        read_height(path)
    (tmp_path / "config.toml").write_text(
        (ROOT / "data/reviewer_experiments/satellites_in_view/at_least_2/config.toml").read_text()
    )
    arguments = [str(tmp_path / "config.toml"), "--output", str(tmp_path), "--threads", "1"]
    assert main(arguments) == 1
    assert "--no-resume" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["at_least_2", "at_least_3", "at_least_4"])
def test_the_stored_results_of_the_repository_can_be_read(name: str) -> None:
    """They have two numbers that are no longer stored, which follow from the layouts."""
    found = read_search(ROOT / "data/reviewer_experiments/satellites_in_view" / name)
    answer = json.loads((found.folder / "answer.json").read_text(encoding="utf-8"))
    assert (found.answer_is, found.smallest.num_sats) == (answer["answer_is"], answer["num_sats"])


def test_room_for_real_orbits_is_a_margin_of_what_they_take() -> None:
    lost_deg = margin_lost_deg(1000e3, 20.0)
    enough, too_little = (
        search(height(kind("delta", (45, 9), to=90, margin_deg=margin_deg)))
        for margin_deg in (lost_deg + 1e-6, lost_deg - 1e-6)
    )
    assert enough.has_room and not too_little.has_room
    assert not search(NOTHING).has_room
    assert "leave gaps" not in meaning(enough)
    said = meaning(too_little)
    assert "has a margin of only 0.0758 degrees, so it would then leave gaps." in said
    assert "Ask for a minimum elevation of 20.2 degrees instead: that answer would still keep 20." in said
    lower = replace(too_little, config=replace(QUESTION, orbit_heights_km=(550.0, 1000.0)))
    assert lower.elevation_with_room_deg == 20.3  # enough for the lowest orbit, which loses the most


def test_every_design_without_room_is_named_and_marked() -> None:
    good, bad = (
        kind("delta", design, to=90, margin_deg=margin_deg)
        for design, margin_deg in (((45, 9), 0.5), ((68, 2), 0.000372))
    )
    found = search(height(replace(good, designs=good.designs + bad.designs)))
    assert [design.num_sats for design in found.without_room] == [68] and found.has_room
    lines = tables(found).splitlines()
    designs = [line for line in lines if " x " in line and "each" not in line]
    margins = [line.partition("fewest")[0].split()[-1] for line in designs]
    assert margins == ["0.5000", "0.0003*"]
    assert "  * If all its satellites flew 7 km lower, it would leave gaps." in lines
    assert "Those marked with * would then leave gaps." in meaning(found)
    assert "Ask for a minimum elevation of 20.2 degrees instead" in meaning(found)
    several = search(found.heights[0], height(good, height_km=1200.0))
    assert "68 in 2*" in tables(several) and several.has_room
    assert "*" not in tables(search(height(good))) + meaning(search(height(good)))


def test_the_orbit_height_whose_smallest_design_uses_all_planes_is_named() -> None:
    """It said "the smallest design" of a search in which that one had fewer planes."""
    at_limit = height(kind("delta", (45, 9), to=90))
    smaller = height(kind("delta", (40, 8), to=90), height_km=1200.0)
    said = meaning(search(at_limit, smaller, max_num_planes=9))
    assert "At 1000 km, the smallest design uses all 9 planes that you allowed." in said
    assert "The smallest design uses all 9 planes" in meaning(search(at_limit, max_num_planes=9))


def test_what_to_ask_for_instead_keeps_what_was_asked_for(tmp_path: Path) -> None:
    """Against the exact check: the smallest design fails 7 km lower, that of the other search does not."""
    asked = replace(QUESTION, kind="delta", latitude_range_deg=(59.8, 71.2))
    found = find_smallest(asked, tmp_path / "asked", num_threads=1)
    assert not found.has_room
    instead = replace(asked, min_elevation_deg=found.elevation_with_room_deg)
    with_room = find_smallest(instead, tmp_path / "instead", num_threads=1)
    covers = [
        check_exactly(
            replace(one.smallest.design(), orbit_height_m=1000e3 - LOWER_BY_m), zone_of(asked)
        ).is_covered
        for one in (found, with_room)
    ]
    assert covers == [False, True]


def test_nothing_is_complete_at_an_infinite_size_by_accident() -> None:
    assert math.isinf(kind("delta", to=9, at_any_size=True).complete_up_to)
    assert kind("delta", to=9, at_any_size=True, is_finished=False).complete_up_to == 9
