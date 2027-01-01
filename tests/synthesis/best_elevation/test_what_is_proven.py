"""Each property of a result that says "proven", and each that a sentence rests on, asked of results built by
hand: where it holds, where it must say no, and without any design."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from tests.synthesis.best_elevation.by_hand import QUESTION, height, kind, rated, search
from walkersim.synthesis.best_elevation.report import BETWEEN_IS_OPEN, answer, tables
from walkersim.synthesis.best_elevation.result_files import read_height, write_height
from walkersim.synthesis.best_elevation.search_result import (
    FINISHED,
    NO_ORBIT_COMES_NEAR,
    NONE_ABOVE_THE_HORIZON,
    NOT_BEGUN,
    ONLY_BEGUN,
    SETTLED_IN_PART,
    SOME_UNDECIDED,
    STOPPED,
    not_searched_yet,
)
from walkersim.web import elevation_words

PROVEN = height(kind("delta", (10.0, 2), (20.0, 4)), kind("star", (15.0, 3)))
NOTHING = height(kind("delta"), kind("star"))
LAST_IN_DOUBT = height(kind("delta", (10.0, 2), (20.0, 4), limits={2: 10.01, 4: 20.5}))
STOPPED_WITH_DOUBT = height(
    kind("delta", (10.0, 2), (20.0, 4), limits={2: 12.0, 4: 20.01}, settled=3), kind("star", settled=3)
)


def test_the_best_is_proven_only_if_no_kind_may_reach_a_step_more() -> None:
    assert PROVEN.has_proven_best and PROVEN.kinds[1].answer.has_proven_best
    assert not LAST_IN_DOUBT.has_proven_best and not LAST_IN_DOUBT.kinds[0].answer.has_proven_best
    assert not height(kind("delta", (20.0, 4)), kind("star", limits={3: 20.5})).has_proven_best
    assert not STOPPED_WITH_DOUBT.has_proven_best
    assert not NOTHING.has_proven_best and not NOTHING.kinds[0].answer.has_proven_best


def test_every_line_is_the_best_only_if_each_is_proven() -> None:
    assert PROVEN.every_line_is_best and not PROVEN.lines_in_doubt
    assert [line.design.num_planes for line in PROVEN.designs] == [2, 3, 4]
    assert all(map(PROVEN.is_proven_best, PROVEN.designs))
    assert not LAST_IN_DOUBT.every_line_is_best
    assert [line.design.num_planes for line in LAST_IN_DOUBT.lines_in_doubt] == [4]
    assert not NOTHING.every_line_is_best and not NOTHING.lines_in_doubt


def test_a_stopped_search_does_not_hide_a_settled_line_in_doubt() -> None:
    assert [line.design.num_planes for line in STOPPED_WITH_DOUBT.lines_in_doubt] == [2]
    assert elevation_words.about_the_lines(STOPPED_WITH_DOUBT) == (
        "Each line is proven, but not everything with more than 3 orbital planes was searched, so there may "
        "be better ones. With 3 orbital planes or fewer, for some it is too close to call."
    )
    only_stopped = height(kind("delta", (10.0, 2), (20.0, 4), settled=3))
    assert elevation_words.about_the_lines(only_stopped).endswith("so there may be better ones.")


def test_the_fewest_planes_are_proven_only_if_none_with_fewer_stays_above_the_horizon() -> None:
    assert PROVEN.has_fewest_planes and height(kind("delta", (10.0, 1))).has_fewest_planes
    in_doubt = height(kind("delta", (20.0, 4), limits={2: 5.0, 4: 20.01}))
    assert not in_doubt.has_fewest_planes
    assert (in_doubt.limit_with_fewer_planes.num_planes, in_doubt.none_covers(3)) == (3, False)
    assert not height(kind("delta", (20.0, 4), settled=2)).has_fewest_planes
    assert not NOTHING.has_fewest_planes and NOTHING.limit_with_fewer_planes is None


def test_none_covers_only_if_everything_is_settled_at_the_horizon() -> None:
    assert NOTHING.none_covers() and NOTHING.kinds[0].none_covers()
    assert PROVEN.none_covers(1) and not PROVEN.none_covers(2)
    assert not height(kind("delta"), kind("star", limits={2: 0.04})).none_covers()
    part = height(kind("delta", settled=3))
    assert part.none_covers(3) and not part.none_covers(4) and not part.none_covers()


def test_why_there_is_no_answer() -> None:
    never = replace(kind("delta"), fewest_at_horizon=None)
    assert NOTHING.why_no_answer == NONE_ABOVE_THE_HORIZON
    assert height(never).why_no_answer == NO_ORBIT_COMES_NEAR
    assert height(kind("delta", limits={3: 0.04})).why_no_answer == SOME_UNDECIDED
    assert height(kind("delta", settled=3)).why_no_answer == STOPPED
    assert PROVEN.why_no_answer is None


def test_what_none_with_at_most_so_many_reaches_is_out_of_reach_for_exactly_so_many() -> None:
    """The limit for exactly 60 was 20.30 and that for at most 60 was 20.01. The page said that what lies
    between is open."""
    fewer = kind("delta", (20.0, 5), num_sats=55)
    found = height(fewer, uses_all=rated(20.0, 6), none_with_all_deg=20.3)
    assert found.none_with_all_reaches_deg == 20.01 and found.has_proven_best_of_all_satellites
    for said in (elevation_words.with_all(found, QUESTION), answer(QUESTION, found)):
        assert "20.01" in said and "20.3" not in said and BETWEEN_IS_OPEN not in said
    in_doubt = height(fewer, uses_all=rated(19.0, 6), none_with_all_deg=19.5)
    assert in_doubt.none_with_all_reaches_deg == 19.5 and not in_doubt.has_proven_best_of_all_satellites
    assert not NOTHING.has_proven_best_of_all_satellites
    none = height(fewer, none_with_all_deg=0.0)
    assert none.none_with_all_covers and not none.has_proven_best_of_all_satellites
    assert not height(fewer, none_with_all_deg=0.5).none_with_all_covers


def test_how_far_the_search_of_a_kind_is() -> None:
    assert not_searched_yet("delta", 9).how_far == NOT_BEGUN
    assert kind("delta", (5.0, 1), settled=0).how_far == ONLY_BEGUN
    assert kind("delta", settled=3).how_far == SETTLED_IN_PART
    assert kind("delta").how_far == FINISHED


def test_a_finished_kind_without_a_design_is_not_described_at_0_degrees() -> None:
    found = height(kind("delta"), kind("star", settled=3))
    said = answer(QUESTION, found)
    assert "no Walker Delta of those searched keeps a satellite above the horizon;" in said
    shown = elevation_words.what_is_open(found, is_over=True)
    assert shown[0] == "No Walker Delta of those searched is enough."
    assert "0.00" not in said + " ".join(shown)


def test_a_bound_names_what_was_searched() -> None:
    """Of Walker Stars 22 are needed there, but a single ring of 7 Deltas is enough."""
    config = replace(QUESTION, kind="star", num_sats=8, max_num_planes=3)
    (star,) = height(replace(kind("star"), fewest_at_horizon=22)).kinds
    needs = "needs at least 22 satellites."
    limited = "of those searched, with at most 3 orbital planes,"
    for said in (answer(config, height(star)), elevation_words.too_few(height(star), config)):
        assert said.endswith(f"For that, a Walker Star {limited} {needs}")
        assert "That takes" not in said
    enough = replace(config, num_sats=30)
    assert "needs at least" not in answer(enough, height(star))  # the bound is not the reason then


def test_open_limits_leave_out_what_was_not_settled() -> None:
    assert [limit.num_planes for limit in STOPPED_WITH_DOUBT.open_limits] == [2]
    assert PROVEN.open_limits == NOTHING.open_limits == []
    assert "With up to 2 planes, none of those searched reaches 12.00" in tables(search(STOPPED_WITH_DOUBT))


@pytest.mark.parametrize("missing", ["planes_settled", "is_finished", "fewest_at_horizon"])
def test_a_stored_result_without_a_field_is_not_read_as_proven(tmp_path: Path, missing: str) -> None:
    (tmp_path / "heights").mkdir()
    write_height(tmp_path, STOPPED_WITH_DOUBT)
    (path,) = (tmp_path / "heights").iterdir()
    assert read_height(path) == STOPPED_WITH_DOUBT
    stored = json.loads(path.read_text(encoding="utf-8"))
    for part in (stored, stored["kinds"][0], stored["kinds"][0]["answer"]):
        part.pop(missing, None)
    path.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(ValueError, match=f"does not say {missing}.*walkersim synthesize best-elevation"):
        read_height(path)
