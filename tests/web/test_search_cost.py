"""The estimate of a search's work against searches that were run."""

from itertools import product

import numpy as np
import pytest

from walkersim.web.choices import HEIGHT_CHOICES, IN_VIEW_CHOICES, VIEW_CHOICES
from walkersim.web.configuration_text import as_text
from walkersim.web.form import configurations_of, read_answers
from walkersim.web.limits import check_configuration, num_designs_per_height
from walkersim.web.search_cost import expected_num_sats, expected_work
from walkersim.web.settings import load_settings

FOUND = [
    ({"places": "Greenland"}, 48),
    ({"places": "Denmark"}, 39),
    ({"places": "The tropics"}, 48),
    ({"places": "Netherlands", "view": "blocked"}, 63),
    ({"places": "Greenland", "height": "low"}, 132),
    ({"places": "The whole Earth", "height": "higher", "view": "open"}, 55),
    ({"places": "The whole Earth"}, 135),
    ({"places": "The whole Earth", "arrangement": "star", "height": "low"}, 252),
    ({"places": "Greenland", "arrangement": "star"}, 56),
]
"""Answers on the first page, and the number of satellites that the search found with at most 12 rings."""


@pytest.mark.parametrize(("fields", "num_sats"), FOUND)
def test_the_expected_size_is_near_what_was_found(fields: dict[str, str], num_sats: int) -> None:
    (config,) = configurations_of(read_answers({"arrangement": "delta", "most_rings": "12"} | fields))
    (orbit_height_km,) = config.orbit_height_values_km()
    assert expected_num_sats(config, orbit_height_km) == pytest.approx(num_sats, rel=0.15)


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
        wanted = {"arrangement": "delta", "in_view": "own", "min_satellites_in_view": str(number)}
        (config,) = configurations_of(read_answers(wanted | fields))
        expected.append(expected_num_sats(config, 1000.0))
    assert np.divide(expected, expected[0]) == pytest.approx(np.divide(found, found[0]), rel=0.15)


def test_a_search_is_more_work_from_a_lower_orbit_and_for_a_wider_band() -> None:
    def work(**fields: str) -> float:
        (config,) = configurations_of(read_answers({"arrangement": "delta"} | fields))
        return expected_work(config)

    assert (
        work(places="Greenland")
        < work(places="The whole Earth")
        < work(places="The whole Earth", height="low")
    )
    assert work(places="Greenland") < work(places="Greenland", view="blocked")
    assert work(places="Greenland") < work(places="Greenland", in_view="two")


def test_no_more_layouts_are_expected_than_there_are() -> None:
    fields = {
        "height": "own",
        "lowest_km": "150",
        "highest_km": "150",
        "most_rings": "4",
        "most_per_ring": "9",
    }
    (config,) = configurations_of(read_answers({"arrangement": "delta"} | fields))
    num_layouts = num_designs_per_height(config) / 91
    assert num_layouts <= expected_work(config) <= num_layouts * (1 + 91 * 4 * 9 / 3000)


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
    (config,) = configurations_of(read_answers({"arrangement": "delta"} | fields))
    assert 0 < expected_work(config) <= num_designs_per_height(config)


def test_the_public_limits_allow_every_choice_on_the_first_page() -> None:
    public = load_settings(is_public=True)
    for view, in_view, height in product(VIEW_CHOICES, IN_VIEW_CHOICES, HEIGHT_CHOICES):
        fields = {
            "places": "The whole Earth",
            "view": view.key,
            "in_view": in_view.key,
            "height": height.key,
            "arrangement": "both",
        }
        for config in configurations_of(read_answers(fields)):
            assert check_configuration(as_text(config), public).work > 0
