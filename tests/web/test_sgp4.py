"""The choice of SGP4 on the first page, the job that it makes, and what the result says for each outcome."""

import re
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.synthesis.smallest import by_hand
from tests.web.test_pages import check_words_of_the_field, data, idle, run, said_to_everybody, text_of
from walkersim.synthesis.smallest.sgp4_answer import (
    DesignFound,
    GridTested,
    OnCircles,
    Sgp4Answer,
    has_sun_and_moon,
)
from walkersim.web import sgp4_words
from walkersim.web.about_limit import about_limit
from walkersim.web.app import create_app
from walkersim.web.configuration_text import as_text
from walkersim.web.form import Answers, answers_from, configuration_from, read_answers
from walkersim.web.job_commands import commands_of
from walkersim.web.job_types import JobRequest
from walkersim.web.limits import Refusal, check_configuration
from walkersim.web.orbital_mechanics import ENTRIES
from walkersim.web.search_cost import expected_seconds
from walkersim.web.settings import ServerSettings, load_settings

__all__ = ["data", "idle"]

COVERS = OnCircles("covers", 0.1879, 83.6, 20.2)
HAS_A_GAP = OnCircles("has a gap", -0.2, 60.0, 19.8094)


def answer_of(num_sats: int | None, on_circles: OnCircles = COVERS) -> Sgp4Answer:
    """Return an answer beside 45 satellites that are proven for circles."""
    design = num_sats and DesignFound("delta", 5, num_sats // 5, 2, 75.375, None, 1000.0)
    return Sgp4Answer(
        orbit_height_km=1000.0,
        latitude_range_deg=(59.8, 83.6),
        proven_num_sats=45,
        proven_kind="delta",
        proven_num_planes=9,
        is_proven_smallest=True,
        grids=(GridTested("delta", (40, num_sats or 57), 25, (70.375, 83.75), 12_317),),
        kinds_not_tested=("star",),
        num_places=2146,
        num_start_times=3,
        num_moments=6_441,
        moment_layout="random",
        num_days=16.4,
        lowest_elevation_deg=design and 20.2004,
        design=design or None,
        on_circles=on_circles if design else None,
    )


def all_said(answer: Sgp4Answer) -> str:
    compared = sgp4_words.compared_with_circles(answer)
    found = [sgp4_words.what_was_found(answer), *compared]
    circles = sgp4_words.same_on_circles(answer, by_hand.QUESTION)
    return " ".join([sgp4_words.headline(answer), *found, circles, *sgp4_words.what_was_tested(answer)])


def test_as_many_satellites() -> None:
    said = all_said(answer_of(45))
    assert said.startswith("45 satellites, proven on perfect circles and tested with SGP4")
    assert (
        "No coverage gap was found from 59.8° north to 83.6° north, at 2,146 places and 6,441 random moments"
        in said
    )
    assert "That is as many as the smallest number that is enough on perfect circles, 45 satellites." in said
    assert "they would be proven to be enough, with about 20 km to spare" in said


def test_more_satellites() -> None:
    said = all_said(answer_of(50))
    assert said.startswith("50 satellites tested with SGP4, 45 proven on perfect circles")
    assert "That is 5 more than the smallest number that is enough on perfect circles" in said
    assert "each footprint is smaller" in said
    over_the_south = all_said(replace(answer_of(50), latitude_range_deg=(-83.6, -59.8)))
    assert (
        "This is not because of the orbits" in over_the_south and "footprint is smaller" not in over_the_south
    )


def test_fewer_satellites_contradict_nothing_and_are_not_to_be_relied_on() -> None:
    said = all_said(answer_of(40, HAS_A_GAP))
    assert "That is 5 fewer than" in said and "does not contradict the answer for circles" in said
    assert "a small coverage gap that the test has not met" in said and "Do not rely on so few" in said
    assert "fly lower than the circles" in said and "can be enough there" not in said
    over_the_south = all_said(replace(answer_of(40), latitude_range_deg=(-83.6, -59.8)))
    assert "so fewer can be enough there" in over_the_south and "Do not rely on so few" in over_the_south
    assert "they would leave a coverage gap: 60° from the equator" in said and "only 19.81°" in said


def test_fewer_than_an_unsettled_number_are_proven_on_circles() -> None:
    said = all_said(replace(answer_of(40), is_proven_smallest=False))
    assert "45 satellites. For circles it was not settled" in said and "now proven that they are" in said


def test_what_was_found_says_all_that_was_looked_at_with_the_numbers_of_the_answer() -> None:
    said = sgp4_words.what_was_found(replace(answer_of(45), num_start_times=7, num_moments=15_029))
    assert "15,029 random moments, over 16 days from each of 7 starting times" in said
    assert "nowhere found the highest one below 20.2°" in said
    older = sgp4_words.what_was_found(replace(answer_of(45), moment_layout="even"))
    assert "6,441 evenly spaced moments, over 16 days" in older and "random" not in older


def test_what_was_not_tested_is_said() -> None:
    first, *others = sgp4_words.what_was_tested(answer_of(45))
    assert "40 to 45 satellites" in first and "in steps of 0.125°" in first
    others = " ".join(others)
    assert "No Walker Star, because on perfect circles they take over a tenth more" in others
    assert "Anything else was not tested, also what lies between two steps." in others
    assert "may pass" not in others
    assert "Fewer than 40 satellites were not tested, and may pass." in sgp4_words.what_was_tested(
        answer_of(40)
    )
    both = replace(answer_of(45), kinds_not_tested=())
    both = replace(both, grids=(*both.grids, GridTested("star", (41, 44), 25, (90, 90), 900)))
    assert "Walker Stars came second, and only with fewer satellites." in sgp4_words.what_was_tested(both)


def test_other_orbit_heights_are_named_as_not_tested() -> None:
    config = by_hand.QUESTION
    assert sgp4_words.about_other_heights(answer_of(45), replace(config, orbit_heights_km=(1000,))) == ""
    several = replace(config, orbit_heights_km=(800, 1000))
    assert "Only 1000 km was tested" in sgp4_words.about_other_heights(answer_of(45), several)


def test_nothing_passed() -> None:
    answer = answer_of(None)
    assert sgp4_words.headline(answer) == "45 satellites proven on perfect circles, no answer with SGP4"
    assert "Every constellation that was tested has a coverage gap" in sgp4_words.nothing_found(answer)
    assert "40 to 57 satellites" in " ".join(sgp4_words.what_was_tested(answer))


@pytest.mark.parametrize("num_sats", [40, 45, 50])
@pytest.mark.parametrize("on_circles", [COVERS, HAS_A_GAP, OnCircles("undecided", 0.0, 60.0, 20.0)])
def test_no_sentence_calls_an_answer_with_sgp4_proven(num_sats: int, on_circles: OnCircles) -> None:
    for sentence in re.split(r"(?<=\.)\s", all_said(answer_of(num_sats, on_circles))):
        if "proven" in sentence:
            assert "is not proven" in sentence or "circles" in sentence, sentence


def test_what_sgp4_has_and_has_not_is_said() -> None:
    low, high = map(sgp4_words.what_it_includes, (1000, 6000))
    assert low == (
        "SGP4 adds the flattening of the Earth and its difference between north and south to the circle. "
        "It has no air drag here, and no Sun or Moon."
    )
    assert "at this height the pull of the Sun and the Moon" in high
    assert [has_sun_and_moon(height_km) for height_km in (5800, 6000)] == [False, True]
    entry = " ".join(next(entry for entry in ENTRIES if entry.anchor == "sgp4").text)
    for said in (
        "not the complete model",
        "J2",
        "J3",
        "J4",
        "switched off here",
        "the Sun and the Moon",
        "5900 km",
    ):
        assert said in entry


def test_a_smallest_one_in_too_many_planes_is_named_as_not_tested() -> None:
    assert sgp4_words.proven_one_left_out(answer_of(45)) == ""
    a_star = replace(answer_of(45), proven_kind="star")  # whose grid was left out for its size
    assert sgp4_words.proven_one_left_out(a_star) == ""
    said = sgp4_words.proven_one_left_out(replace(answer_of(50), proven_num_planes=45))
    assert "in 45 orbital planes, was not tested" in said


def test_the_north_speaks_for_the_south_only_where_both_are_asked_for() -> None:
    answer = answer_of(45)
    said = sgp4_words.about_the_south(answer, "both")
    assert "tested north of the equator only" in said and "should be the easier" in said
    assert sgp4_words.about_the_south(answer, "north") == ""
    tested_there = replace(answer, latitude_range_deg=(-83.6, -59.8))
    assert sgp4_words.about_the_south(tested_there, "south") == ""


def test_circles_stay_the_default_and_the_choice_comes_back() -> None:
    assert Answers().orbits == "circles"
    assert "test_with_sgp4" not in as_text(configuration_from(Answers()))
    answers = read_answers({"orbits": "sgp4"})
    config = configuration_from(answers)
    assert config.test_with_sgp4 and "test_with_sgp4 = true" in as_text(config)
    assert answers_from(config, answers.places) == answers


def test_the_second_question_has_no_such_choice(idle: TestClient) -> None:
    assert read_answers({"question": "elevation", "orbits": "sgp4"}).orbits == "circles"
    page = text_of(idle.get("/?question=elevation").text)
    assert "There is no test with SGP4 for this question, because" in page


def test_two_in_view_cannot_be_tested() -> None:
    with pytest.raises(Refusal, match="only looks for places without any satellite"):
        configuration_from(read_answers({"orbits": "sgp4", "in_view": "two"}))


def test_the_job_is_one_command_that_a_person_can_type() -> None:
    text = as_text(configuration_from(read_answers({"orbits": "sgp4", "places": "New Zealand"})))
    first, *_ = commands_of(JobRequest("search", text, places=("New Zealand",)))
    assert first.as_typed() == (
        "walkersim synthesize numerical configuration.toml --output result --side south"
    )


def test_what_would_take_too_long_gets_a_limit_of_planes_or_is_refused() -> None:
    public = load_settings(is_public=True)

    def checked(**fields: str):  # noqa: ANN202
        config = configuration_from(read_answers({"orbits": "sgp4", "places": "The whole Earth"} | fields))
        return check_configuration(as_text(config), public)

    assert "up to 25 orbital planes only" in about_limit(checked(height="low"), public)
    with pytest.raises(Refusal, match="With the test with SGP4, this search would probably take about"):
        checked(height="low", view="blocked")
    assert about_limit(checked(places="Greenland"), public) == ""
    several = about_limit(checked(places="Greenland", height="compare"), public)
    assert several.startswith("The test with SGP4 is done from one orbit height only")


def test_the_test_is_part_of_the_expected_time() -> None:
    circles = configuration_from(Answers())
    with_sgp4 = replace(circles, test_with_sgp4=True)
    added_s = expected_seconds(with_sgp4) - expected_seconds(circles)
    assert 7.1 / 2 < added_s < 7.1 * 2  # measured


def test_the_result_shows_both_answers_and_the_design_can_be_looked_at(tmp_path: Path) -> None:
    fields = {"use": "answers", "orbits": "sgp4", "places": "New Zealand", "view": "open", "planes": "six"}
    fields |= {"arrangement": "delta"}
    with TestClient(create_app(tmp_path, ServerSettings(threads_per_job=2))) as anna:
        job = run(anna, "/searches", fields)
        shown = anna.get(job).text
        check_words_of_the_field(shown)
        page = text_of(shown)
        assert "New Zealand, minimum elevation 10°, orbit height 1000 km" in page and "also with SGP4" in page
        assert "With SGP4, tested" in page and "On perfect circles, proven" in page
        assert "No coverage gap was found from 52.6° south to 34.4° south" in page
        assert "walkersim synthesize grid result/sgp4/delta/config.toml" in page
        files = anna.get(f"/api{job}").json()["files"]
        assert f"{job}/files/result/sgp4/design.toml" in files
        for sentence in re.split(r"(?<=\.)\s", text_of(said_to_everybody(shown))):
            if "SGP4" in sentence and "proven" in sentence:
                assert "circles" in sentence, sentence

        day = text_of(anna.get(run(anna, f"{job}/simulate-sgp4", {})).text)
        assert "The satellites were moved with SGP4" in day and "moved with SGP4" in day
        assert "This is proven" not in day


def test_a_search_without_the_test_has_nothing_to_look_at(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    assert idle.post(f"{job}/simulate-sgp4").status_code == 422
