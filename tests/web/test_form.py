"""The questions of the first page and the text are two views of the same search."""

import dataclasses
from pathlib import Path

import pytest

from walkersim.config import EvenlySpaced, load_preset
from walkersim.web import form
from walkersim.web.choices import (
    ARRANGEMENT_CHOICES,
    CHOICES,
    HEIGHT_CHOICES,
    IN_VIEW_CHOICES,
    NUMBERS,
    VIEW_CHOICES,
)
from walkersim.web.configuration_text import as_text
from walkersim.web.field_notes import all_notes
from walkersim.web.form import (
    Answers,
    answers_from,
    configurations_of,
    read_answers,
)
from walkersim.web.limits import Refusal, check_configuration
from walkersim.web.places import OTHER_NAMES, all_places, places_by_group
from walkersim.web.settings import ServerSettings
from walkersim.web.world_map import land_path


def test_the_page_opens_with_a_search_that_this_server_accepts() -> None:
    for config in configurations_of(read_answers({})):
        assert config.latitude_range_deg == (59.8, 83.6)
        assert check_configuration(as_text(config), ServerSettings()).config == config


def test_every_place_view_and_height_makes_an_accepted_search_and_comes_back() -> None:
    fields = [{"places": name} for name in all_places()]
    fields += [{"view": choice.key} for choice in VIEW_CHOICES]
    fields += [{"in_view": choice.key} for choice in IN_VIEW_CHOICES]
    fields += [{"in_view": "own", "min_satellites_in_view": "3"}]
    fields += [{"height": choice.key} for choice in HEIGHT_CHOICES]
    fields += [{"arrangement": choice.key} for choice in ARRANGEMENT_CHOICES]
    for entered in fields:
        answers = read_answers(entered)
        first = configurations_of(answers)[0]
        checked = check_configuration(as_text(first), ServerSettings())
        assert answers_from(checked.config, answers.places, answers.arrangement) == answers, entered


def test_every_answer_can_be_checked_and_has_a_field_on_the_page() -> None:
    names = [field.name for field in dataclasses.fields(Answers)]
    assert sorted(names) == sorted(["places", *CHOICES, *NUMBERS])
    page = (Path(form.__file__).parent / "templates/start.html").read_text(encoding="utf-8")
    assert [name for name in names if f'name="{name}"' not in page and f'number("{name}"' not in page] == []


def test_a_changed_text_keeps_the_wish_for_both_arrangements_if_there_are_both() -> None:
    delta, star = configurations_of(Answers())
    assert answers_from(delta, ("Greenland",), "both").arrangement == "both"
    assert answers_from(delta, ("Greenland",)).arrangement == "delta"
    assert answers_from(star, ("Greenland",), "both").arrangement == "star"


def test_the_number_in_view_is_asked_of_both_kinds_of_constellation() -> None:
    for chosen, number in ({}, 1), ({"in_view": "two"}, 2), ({"in_view": "four"}, 4):
        configs = configurations_of(read_answers(chosen))
        assert [config.min_satellites_in_view for config in configs] == [number, number]


def test_a_range_of_heights_has_its_two_ends_and_a_single_height_is_one() -> None:
    def heights_km(lowest: str, highest: str, number: str) -> list[float]:
        fields = {"height": "own", "lowest_km": lowest, "highest_km": highest, "num_heights": number}
        return configurations_of(read_answers(fields))[0].orbit_height_values_km()

    assert heights_km("500", "1000", "1") == [500, 1000]
    assert heights_km("500", "1000", "3") == [500, 750, 1000]
    assert heights_km("700", "700", "5") == [700]


def test_the_place_decides_the_band() -> None:
    answers = read_answers({"places": "Denmark", "south_deg": "0", "north_deg": "1"})
    assert (answers.south_deg, answers.north_deg) == (54.6, 57.8)
    own = read_answers({"places": "", "south_deg": "-10,5", "north_deg": "1"})
    assert (own.places, own.south_deg) == ((), -10.5)


@pytest.mark.parametrize(
    ("places", "searched", "shown"),
    [
        (["Norway", "Denmark", "Iceland"], (54.6, 71.2), (54.6, 71.2)),
        (["Denmark", "New Zealand"], (34.4, 57.8), (34.4, 57.8)),
        (["New Zealand"], (34.4, 52.6), (-52.6, -34.4)),
        (["Kenya"], (0, 5.5), (0, 5.5)),
        (["Kenya", "Norway"], (0, 71.2), (0, 71.2)),
        (["The whole Earth"], (0, 90), (0, 90)),
    ],
)
def test_several_places_are_one_search_that_comes_back_with_them(
    places: list[str], searched: tuple[float, float], shown: tuple[float, float]
) -> None:
    answers = read_answers({"places": "\n".join(places)})
    config = configurations_of(answers)[0]
    assert sorted(answers.places) == sorted(places)
    assert (answers.south_deg, answers.north_deg) == shown
    assert config.latitude_range_deg == searched
    assert answers_from(config, answers.places, "both") == answers
    other_band = dataclasses.replace(config, latitude_range_deg=(10.0, 20.0))
    assert answers_from(other_band, answers.places).places == ()


def test_the_order_in_which_places_are_chosen_makes_no_difference() -> None:
    assert read_answers({"places": "Norway\nDenmark"}) == read_answers({"places": "\nDenmark\nNorway\n"})


def test_both_arrangements_are_two_searches() -> None:
    delta, star = configurations_of(Answers(arrangement="both"))
    assert (delta.kind, star.kind) == ("delta", "star")
    assert star.inclination_deg == EvenlySpaced(first=90, last=90, count=1)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"places": "Denmark\n<b>Nowhere</b>"}, "no place called “<b>Nowhere</b>”"),
        ({"places": "", "south_deg": "80", "north_deg": "60"}, "south of the northern"),
        ({"places": "", "south_deg": "x"}, "southern edge must be a number"),
        ({"places": "", "south_deg": "nan"}, "southern edge must be a number"),
        ({"view": "own", "min_elevation_deg": "95"}, "between 0 and 80"),
        ({"view": "<script>"}, "one of the minimum elevations"),
        ({"height": "own", "lowest_km": "10", "highest_km": "10"}, "between 100 and 50,000"),
        ({"height": "own", "lowest_km": "900", "highest_km": "800"}, "must not be above"),
        ({"first_tilt_deg": "0", "last_tilt_deg": "2"}, "Allow a larger inclination"),
        ({"height": "own", "num_heights": "0"}, "between 1 and"),
        ({"most_rings": "2.5"}, "whole number"),
        ({"most_rings": "1"}, "between 2 and"),
        ({"arrangement": "?"}, "kinds of constellation"),
        ({"in_view": "?"}, "numbers of satellites in view"),
        ({"in_view": "own", "min_satellites_in_view": "0"}, "satellites in view must be between 1 and 20"),
        ({"in_view": "own", "min_satellites_in_view": "1.5"}, "satellites in view must be a whole number"),
    ],
)
def test_an_impossible_answer_is_refused_in_the_words_of_the_page(
    fields: dict[str, str], message: str
) -> None:
    with pytest.raises(Refusal, match=message):
        configurations_of(read_answers(fields))


def test_a_search_that_the_questions_cannot_express_has_no_answers() -> None:
    assert answers_from(load_preset("regional_delta")) is None


def test_the_places_lie_where_they_should() -> None:
    places = all_places()
    assert len(places) > 200
    assert all(-90 <= place.south_deg < place.north_deg <= 90 for place in places.values())
    assert places["Australia"].south_deg == -43.7  # without Macquarie Island
    assert places["France"].south_deg == 41.3  # without French Guiana
    assert places["United Kingdom"].north_deg == 60.9  # with Shetland
    assert places["Baltic Sea"].north_deg == 65.9  # with the Gulf of Bothnia
    assert places["Barents Sea"].south_deg < 71 < 78 < places["Barents Sea"].north_deg  # Norway to Svalbard
    assert places["Northern Norway"].south_deg == 64.9  # Nordland begins at 64° 56'
    assert places["Northern Norway"].north_deg == places["Norway"].north_deg
    assert places["Scotland"].north_deg == places["United Kingdom"].north_deg
    nordic = places["The Nordic countries up to the North Pole"]
    assert (nordic.south_deg, nordic.north_deg) == (places["Denmark"].south_deg, 90)
    assert all(part in places for place in places.values() for part in place.far_parts)
    assert "Greenland" in places["Denmark"].far_parts and "Macquarie Island" in places["Australia"].far_parts
    assert set(OTHER_NAMES) <= set(places)
    grouped = [place for group in places_by_group().values() for place in group]
    assert sorted(place.name for place in grouped) == sorted(places)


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
