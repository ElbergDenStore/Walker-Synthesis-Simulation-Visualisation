"""What the pages say in words: titles that tell results apart, and numbers with the digits that count."""

import pytest

from walkersim.web.configuration_text import as_text
from walkersim.web.form import configuration_from, read_answers
from walkersim.web.job_types import DesignChoice, Job, JobRequest
from walkersim.web.places import all_places
from walkersim.web.titles import title_of
from walkersim.web.wording import latitude_on_map, not_quite


def title_with(kind: str = "search", design: DesignChoice | None = None, **fields: str) -> str:
    """Return the title of a job that was asked for with these answers."""
    answers = read_answers({"places": "The whole Earth", "height": "low"} | fields)
    text = as_text(configuration_from(answers))
    kind = "best_elevation" if answers.question == "elevation" else kind
    request = JobRequest(kind, text, places=answers.places, design=design)
    return title_of(Job("x", request, "done", 0.0, None, None, 0, ""))


def test_every_answer_that_differs_is_in_the_title() -> None:
    assert title_with() == "The whole Earth, minimum elevation 20°, orbit height 550 km"
    differences = [
        {"places": "Alaska"},
        {"places": "", "south_deg": "10", "north_deg": "20"},
        {"view": "blocked"},
        {"question": "elevation"},
        {"question": "elevation", "num_sats": "24"},
        {"question": "elevation", "planes": "six"},
        {"view": "own", "min_elevation_deg": "25"},
        {"in_view": "two"},
        {"in_view": "own", "min_satellites_in_view": "3"},
        {"height": "compare"},
        {"arrangement": "delta"},
        {"arrangement": "star"},
        {"planes": "six"},
        {"planes": "own", "most_planes": "40"},
        {"lowest_inclination_deg": "30"},
        {"highest_inclination_deg": "80"},
    ]
    ten = list(all_places())[10:20]
    differences += [
        {"places": "Denmark\nNorway"},
        {"places": "Denmark\nNorway\nIceland"},
        {"places": "\n".join(ten)},
        {"places": "\n".join([*ten, "Iceland"])},
    ]
    titles = [title_with(), *(title_with(**fields) for fields in differences)]
    assert len(set(titles)) == len(titles), titles


def test_a_title_says_how_many_must_be_in_view_if_it_is_more_than_one() -> None:
    assert title_with(in_view="two") == (
        "The whole Earth, minimum elevation 20°, at least 2 satellites in view, orbit height 550 km"
    )


def test_a_title_stays_readable_with_ten_places() -> None:
    assert title_with(places="Denmark\nNorway\nLapland, in Finland") == (
        "Denmark, Norway and Lapland, minimum elevation 20°, orbit height 550 km"
    )
    ten = "Austria\nBelgium\nDenmark\nFinland\nFrance\nGermany\nIceland\nItaly\nNorway\nSweden"
    assert title_with(places=ten) == (
        "Austria, Belgium, Denmark and 7 more, from 36.6° north to 71.2° north, minimum elevation 20°, "
        "orbit height 550 km"
    )


def test_two_questions_about_designs_have_two_titles() -> None:
    star = DesignChoice(550, 17, 30, 90, None)
    assert title_with("nearest_miss", star, view="blocked") == (
        "The whole Earth, minimum elevation 30°, orbit height 550 km: why not fewer than 510 satellites?"
    )
    assert title_with("explanation", star).endswith(
        "the worst place for 17 orbital planes of 30 satellites, inclination 90°"
    )


@pytest.mark.parametrize(
    ("stood_deg", "limit_deg", "said"),
    [
        (29.99796, 30, "29.998°"),
        (19.7756, 20, "19.78°"),
        (12.34, 20, "12.3°"),
        (19.99999996, 20, "19.99999996°"),
    ],
)
def test_a_near_miss_never_looks_like_the_limit(stood_deg: float, limit_deg: float, said: str) -> None:
    assert not_quite(stood_deg, limit_deg) == f"at an elevation of only {said}"


def test_a_satellite_below_the_horizon_has_no_number() -> None:
    assert not_quite(-3, 20) == "still below the horizon"


def test_degrees_beside_the_handles_are_short() -> None:
    said = [latitude_on_map(value) for value in (71.2, -34.83, 0, 90)]
    assert said == ["71.2° N", "34.8° S", "0°", "90° N"]
