"""What the pages say about the strip on the other side of the equator, which is served as well."""

import pytest

from walkersim.web.about_strip import about_other_side
from walkersim.web.strips import strip_to_show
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
def test_the_other_strip_is_described_by_what_reaches_into_it(places: tuple[str, ...], said: str) -> None:
    (text,) = about_other_side(places, strip_to_show(places))
    assert text.startswith("The same satellites serve the lighter strip too")
    assert said in text


@pytest.mark.parametrize(
    ("strip", "said"),
    [
        ((0.0, 10.0), "In the south it takes in all or part of Brazil, "),
        ((59.6, 61.0), "In the south there is almost nothing but sea in it."),
        ((-90.0, -84.0), "In the north there is almost nothing but sea in it."),
    ],
)
def test_a_strip_of_ones_own_has_another_side_too(strip: tuple[float, float], said: str) -> None:
    (text,) = about_other_side((), strip)
    assert said in text


def test_a_strip_that_is_its_own_mirror_image_has_no_other_side() -> None:
    assert about_other_side((), (-5.0, 5.0)) == []
    for name in ("Kenya", "The whole Earth"):
        assert about_other_side((name,), strip_to_show((name,))) == []


def test_places_on_both_sides_asked_for_both_strips() -> None:
    places = ("Denmark", "New Zealand")
    (text,) = about_other_side(places, strip_to_show(places))
    assert text.startswith("The same satellites serve both strips")


def test_the_map_has_as_much_land_as_the_earth() -> None:
    assert share_of_land((-90, 90)) == pytest.approx(0.29, abs=0.01)
    assert share_of_land((84, 90)) == 0
