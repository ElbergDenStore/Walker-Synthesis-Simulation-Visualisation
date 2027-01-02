"""The estimate of how long a search takes, against searches that were run."""

from itertools import product

import numpy as np
import pytest

from walkersim.config import SynthesisConfig, load_preset
from walkersim.web.choices import ARRANGEMENT_CHOICES, HEIGHT_CHOICES, IN_VIEW_CHOICES, VIEW_CHOICES
from walkersim.web.configuration_text import as_text
from walkersim.web.form import configuration_from, read_answers
from walkersim.web.limits import check_configuration
from walkersim.web.places import COMMON_PLACES
from walkersim.web.search_cost import expected_num_sats, expected_seconds, num_designs_per_height
from walkersim.web.settings import load_settings

EARTH = {"places": "The whole Earth"}
MEASURED = [
    ({"places": "Greenland", "view": "open", "height": "compare"}, 54, 12.1),
    ({"places": "Africa", "view": "open", "height": "low"}, 78, 12.4),
    ({"places": "Europe without Russia", "height": "middle"}, 114, 17.6),
    ({"places": "The Nordic countries up to the North Pole", "height": "low"}, 150, 23.2),
    (EARTH | {"view": "open", "height": "low"}, 142, 27.2),
    (EARTH, 131, 31.9),
    ({"places": "The tropics", "view": "open", "height": "compare"}, 60, 48.9),
    ({"places": "India", "height": "low"}, 171, 68.1),
    ({"places": "Africa", "height": "low"}, 191, 87.9),
    (EARTH | {"view": "open", "height": "compare"}, 160, 110.0),
    (EARTH | {"view": "blocked", "height": "low", "planes": "own", "most_planes": "25"}, 646, 147.8),
    ({"places": "United States of America", "height": "low"}, 270, 147.9),
    (EARTH | {"height": "low"}, 314, 161.8),
    ({"places": "Europe without Russia", "height": "compare"}, 243, 230.4),
    (EARTH | {"view": "blocked", "height": "compare", "planes": "own", "most_planes": "25"}, 760, 503.6),
]
"""Answers on the first page, the satellites of the smallest Walker Delta from the lowest height, and the
seconds of processor time that both kinds of constellation took (docs/server.md)."""


@pytest.mark.parametrize(("fields", "num_sats", "seconds"), MEASURED)
def test_the_estimate_is_near_what_was_measured(
    fields: dict[str, str], num_sats: int, seconds: float
) -> None:
    config = configuration_from(read_answers(fields))
    lowest_km = min(config.orbit_height_values_km())
    assert expected_num_sats(config, lowest_km) == pytest.approx(num_sats, rel=0.25)
    # Too low by a third at most, except at the equator, where larger margins take most of the time. These
    # are what a search leaves out first when its time is over.
    assert 0.5 < expected_seconds(config) / seconds < 3.5


MEASURED_BEST_ELEVATIONS = [
    ({"num_sats": "60"}, 9.9),
    ({"num_sats": "100"}, 21.1),
    ({"num_sats": "200", "planes": "own", "most_planes": "25"}, 51.5),
    ({"num_sats": "200"}, 107.2),
    ({"num_sats": "300"}, 324.1),
    ({"num_sats": "100", "height": "low"}, 19.2),
    ({"num_sats": "200", "places": "Denmark"}, 89.3),
    ({"num_sats": "100", "places": "Africa"}, 34.6),
    ({"num_sats": "100", "places": "Africa", "height": "low"}, 29.4),
    ({"num_sats": "100", "places": "India"}, 36.5),
    ({"num_sats": "100", "places": "The tropics"}, 107.5),
    ({"num_sats": "150", "places": "The tropics", "planes": "own", "most_planes": "25"}, 144.8),
    ({"num_sats": "200", "places": "Kenya", "height": "low"}, 356.3),
    (EARTH | {"num_sats": "60"}, 45.9),
    (EARTH | {"num_sats": "150"}, 135.3),
    (EARTH | {"num_sats": "150", "in_view": "two"}, 96.9),
    (EARTH | {"num_sats": "150", "height": "low"}, 92.1),
    ({"num_sats": "500", "height": "low", "planes": "own", "most_planes": "25"}, 303.2),
    ({"num_sats": "200", "places": "Kenya", "planes": "own", "most_planes": "25"}, 308.4),
    (EARTH | {"num_sats": "300", "height": "low", "arrangement": "delta"}, 210.4),
    (EARTH | {"num_sats": "250", "height": "low", "planes": "own", "most_planes": "25"}, 248.5),
]
"""The same for "How good can N satellites be?": the answers, and the seconds."""


@pytest.mark.parametrize(("fields", "seconds"), MEASURED_BEST_ELEVATIONS)
def test_the_estimate_for_so_many_satellites_is_near_what_was_measured(
    fields: dict[str, str], seconds: float
) -> None:
    expected = expected_seconds(configuration_from(read_answers({"question": "elevation"} | fields)))
    # A search is taken to finish if it is expected to take 0.6 of its time (settings.py).
    assert 0.4 < expected / seconds < 2.5


def test_a_public_website_finishes_the_second_question_for_every_place_and_height() -> None:
    public = load_settings(is_public=True)
    for place, height, in_view in product(COMMON_PLACES, HEIGHT_CHOICES[:-1], IN_VIEW_CHOICES):
        for num_sats, planes in (("60", None), ("150", None), ("190", 25)):
            fields = {"question": "elevation", "places": place, "height": height.key, "num_sats": num_sats}
            config = configuration_from(read_answers(fields | {"in_view": in_view.key}))
            checked = check_configuration(as_text(config), public)
            is_near_equator = place == "The tropics"
            assert not checked.is_too_long_to_finish, fields
            assert checked.config.max_num_planes in (None, planes) or is_near_equator, fields


@pytest.mark.parametrize(
    ("fields", "found"),
    [
        ({"places": "Greenland"}, (46, 81, 112, 150)),
        ({"places": "Denmark"}, (39, 72, 104, 140)),
        ({"places": "The tropics"}, (48, 78, 125, 154)),
    ],
)
def test_the_expected_size_grows_with_the_number_in_view_as_what_was_found(
    fields: dict[str, str], found: tuple[int, ...]
) -> None:
    expected = []
    for number in range(1, len(found) + 1):
        wanted = {"in_view": "own", "min_satellites_in_view": str(number)}
        expected.append(expected_num_sats(configuration_from(read_answers(wanted | fields)), 1000.0))
    assert np.divide(expected, expected[0]) == pytest.approx(np.divide(found, found[0]), rel=0.15)


def test_a_search_takes_longer_from_a_lower_orbit_for_a_wider_band_and_with_more_planes() -> None:
    def seconds(**fields: str) -> float:
        return expected_seconds(configuration_from(read_answers(fields)))

    earth = EARTH["places"]
    assert seconds(places="Greenland") < seconds(places=earth) < seconds(places=earth, height="low")
    assert seconds(places="Greenland") < seconds(places="Greenland", view="blocked")
    assert seconds(places="Greenland") < seconds(places="Greenland", in_view="two")
    assert seconds(places="Greenland", arrangement="star") < seconds(places="Greenland", arrangement="delta")
    large = {"places": earth, "view": "blocked", "height": "low"}
    assert seconds(planes="three", **large) < seconds(planes="twelve", **large) < seconds(**large)


@pytest.mark.parametrize(
    "fields",
    [
        {"view": "own", "min_elevation_deg": "80", "height": "own", "lowest_km": "100", "highest_km": "100"},
        {"places": "", "south_deg": "0", "north_deg": "0"},
        {"places": "", "south_deg": "90", "north_deg": "90"},
        {"places": "", "south_deg": "-90", "north_deg": "-90"},
        {"height": "own", "lowest_km": "50000", "highest_km": "50000"},
    ],
)
def test_the_edges_of_what_can_be_asked_have_an_estimate(fields: dict[str, str]) -> None:
    assert expected_seconds(configuration_from(read_answers(fields))) > 0


def test_a_grid_search_has_no_more_layouts_than_its_grid() -> None:
    config = load_preset("global_delta")
    assert isinstance(config, SynthesisConfig)
    num_layouts = num_designs_per_height(config) / config.inclination_deg.count
    num_heights = len(config.orbit_height_values_km())
    assert 0 < expected_seconds(config) < 0.01 * num_layouts * num_heights


def test_the_public_website_takes_every_choice_of_the_first_page() -> None:
    public = load_settings(is_public=True)
    num_finished = 0
    choices = list(product(COMMON_PLACES, VIEW_CHOICES, IN_VIEW_CHOICES, HEIGHT_CHOICES, ARRANGEMENT_CHOICES))
    for place, view, in_view, height, arrangement in choices:
        fields = {
            "places": place,
            "view": view.key,
            "in_view": in_view.key,
            "height": height.key,
            "arrangement": arrangement.key,
        }
        checked = check_configuration(as_text(configuration_from(read_answers(fields))), public)
        num_finished += not checked.is_too_long_to_finish
        if in_view.number == 1 and height.key != "compare":
            assert not checked.is_too_long_to_finish, fields
    assert num_finished > 0.85 * len(choices)
