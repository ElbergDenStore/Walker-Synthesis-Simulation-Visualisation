"""What the pages say about the band on the other side of the equator, which is covered as well."""

import pytest

from walkersim.web.about_band import about_other_side
from walkersim.web.latitude_bands import band_to_show
from walkersim.web.world_map import share_of_land


@pytest.mark.parametrize(
    ("places", "said"),
    [
        (
            ("Denmark",),
            "In the south it takes in all or part of South Georgia and the Islands, Chile, Argentina and "
            "Macquarie Island. Less than 1 % of it is land.",
        ),
        (("Greenland",), "In the south it takes in all or part of Antarctica. About 32 % of it is land."),
        (("New Zealand",), "In the north it takes in all or part of China, "),
    ],
)
def test_the_other_band_is_described_by_what_reaches_into_it(places: tuple[str, ...], said: str) -> None:
    (text,) = about_other_side(places, band_to_show(places))
    assert text.startswith("The same satellites cover the mirror band too")
    assert said in text


@pytest.mark.parametrize(
    ("band", "said"),
    [
        ((0.0, 10.0), "In the south it takes in all or part of Brazil, "),
        ((59.6, 61.0), "In the south there is almost nothing but sea in it."),
        ((-90.0, -84.0), "In the north there is almost nothing but sea in it."),
    ],
)
def test_a_band_of_ones_own_has_another_side_too(band: tuple[float, float], said: str) -> None:
    (text,) = about_other_side((), band)
    assert said in text


def test_a_band_that_is_its_own_mirror_image_has_no_other_side() -> None:
    assert about_other_side((), (-5.0, 5.0)) == []
    for name in ("Kenya", "The whole Earth"):
        assert about_other_side((name,), band_to_show((name,))) == []


def test_places_on_both_sides_asked_for_both_bands() -> None:
    places = ("Denmark", "New Zealand")
    (text,) = about_other_side(places, band_to_show(places))
    assert text.startswith("The same satellites cover both latitude bands")


def test_the_map_has_as_much_land_as_the_earth() -> None:
    assert share_of_land((-90, 90)) == pytest.approx(0.29, abs=0.01)
    assert share_of_land((84, 90)) == 0
