"""The questions of the first page and the text are two views of the same search."""

import dataclasses

import pytest

from walkersim.config import EvenlySpaced, load_preset
from walkersim.web.configuration_text import as_text
from walkersim.web.field_notes import all_notes
from walkersim.web.form import (
    HEIGHT_CHOICES,
    VIEW_CHOICES,
    Answers,
    answers_from,
    configurations_of,
    read_answers,
)
from walkersim.web.limits import Refusal, check_configuration
from walkersim.web.places import all_places
from walkersim.web.settings import ServerSettings
from walkersim.web.world_map import land_path


def test_the_page_opens_with_a_search_that_this_server_accepts() -> None:
    (config,) = configurations_of(read_answers({}))
    assert config.latitude_range_deg == (59.8, 83.6)
    assert check_configuration(as_text(config), ServerSettings()).config == config


def test_every_place_view_and_height_makes_an_accepted_search_and_comes_back() -> None:
    fields = [{"place": name} for name in all_places()]
    fields += [{"view": choice.key} for choice in VIEW_CHOICES]
    fields += [{"height": choice.key} for choice in HEIGHT_CHOICES]
    fields += [{"arrangement": "star"}]
    for entered in fields:
        answers = read_answers(entered)
        (config,) = configurations_of(answers)
        checked = check_configuration(as_text(config), ServerSettings())
        assert answers_from(checked.config, answers.place) == answers, entered


def test_the_place_decides_the_band() -> None:
    answers = read_answers({"place": "Denmark", "south_deg": "0", "north_deg": "1"})
    assert (answers.south_deg, answers.north_deg) == (54.6, 57.8)
    own = read_answers({"place": "", "south_deg": "-10,5", "north_deg": "1"})
    assert (own.place, own.south_deg) == ("", -10.5)
    assert read_answers({"place": "<b>Nowhere</b>"}).place == ""


def test_both_arrangements_are_two_searches() -> None:
    delta, star = configurations_of(Answers(arrangement="both"))
    assert (delta.kind, star.kind) == ("delta", "star")
    assert star.inclination_deg == EvenlySpaced(first=90, last=90, count=1)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"place": "", "south_deg": "80", "north_deg": "60"}, "south of the northern"),
        ({"place": "", "south_deg": "x"}, "southern edge must be a number"),
        ({"place": "", "south_deg": "nan"}, "southern edge must be a number"),
        ({"view": "own", "min_elevation_deg": "95"}, "between 0 and 80"),
        ({"view": "<script>"}, "one of the views"),
        ({"height": "own", "lowest_km": "10", "highest_km": "10"}, "between 100 and 50,000"),
        ({"height": "own", "lowest_km": "900", "highest_km": "800"}, "must not be above"),
        ({"height": "own", "lowest_km": "800", "highest_km": "900", "num_heights": "1"}, "one height only"),
        ({"height": "own", "num_heights": "0"}, "between 1 and"),
        ({"most_rings": "2.5"}, "whole number"),
        ({"most_rings": "1"}, "between 2 and"),
        ({"arrangement": "?"}, "arrangements"),
    ],
)
def test_an_impossible_answer_is_refused_in_the_words_of_the_page(
    fields: dict[str, str], message: str
) -> None:
    with pytest.raises(Refusal, match=message):
        read_answers(fields)


def test_a_search_that_the_questions_cannot_express_has_no_answers() -> None:
    assert answers_from(load_preset("regional_delta")) is None


def test_the_places_lie_where_they_should() -> None:
    places = all_places()
    assert len(places) > 200
    assert all(-90 <= place.south_deg < place.north_deg <= 90 for place in places.values())
    assert places["Australia"].south_deg == -43.7  # without Macquarie Island
    assert places["France"].south_deg == 41.3  # without French Guiana
    assert places["United Kingdom"].north_deg == 60.9  # with Shetland


def test_the_map_is_the_outline_of_the_land() -> None:
    assert land_path().startswith("M") and land_path().endswith("Z")


def test_every_setting_is_described() -> None:
    notes = {(task, table.table): table for task, tables in all_notes().items() for table in tables}
    top = {field.name: field for field in notes["synthesize", ""].fields}
    config_class = type(load_preset("regional_delta"))
    assert list(top) == [field.name for field in dataclasses.fields(config_class)]
    assert top["verification"].expects == '"exact" or "sampled"'
    assert "100 km to 50 000 km" in top["orbit_heights_km"].expects
    assert top["latitude_range_deg"].help == "Region to cover, south to north."
    assert notes["simulate", "link.beams"].fields[1].name == "frequency_reuse_factor"
