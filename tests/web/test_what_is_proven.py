"""The sentences of the pages that could claim more than was proven, or tell a visitor the wrong thing.

Each case is one in which a reader found such a sentence. What is proven is decided in
`walkersim/synthesis/.../search_result.py`; here is what the pages make of it.
"""

import dataclasses
import re

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tests.synthesis.smallest import by_hand
from tests.web.test_best_elevation_page import (
    DELTA,
    QUESTION,
    STAR,
    height_result,
    kind_result,
    stopped,
)
from tests.web.test_pages import check_words_of_the_field, idle, said_to_everybody, text_of
from tests.web.test_search_page import in_folder_of
from walkersim.config import SmallestSearchConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.synthesis.best_elevation.search import PlaneLimit
from walkersim.synthesis.smallest.command import family_of
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout
from walkersim.synthesis.smallest.result_files import zone_of
from walkersim.synthesis.smallest.search_result import HeightResult, not_searched_yet
from walkersim.synthesis.smallest.size_bound import planes_never_cover
from walkersim.web import elevation_words, search_words
from walkersim.web.about_limit import about_limit
from walkersim.web.configuration_text import as_text
from walkersim.web.form import configuration_from, read_answers
from walkersim.web.limits import check_configuration
from walkersim.web.other_question import higher_elevation_after, more_satellites_after
from walkersim.web.real_orbits import what_it_holds_for
from walkersim.web.settings import ServerSettings, load_settings

__all__ = ["idle"]
"""The fixture of test_pages.py: a server whose jobs do not run."""

NORTH = SmallestSearchConfig(
    kind="delta", orbit_heights_km=(1200.0,), latitude_range_deg=(0.0, 90.0), min_elevation_deg=10.0
)


def deltas(num_planes: int, never: tuple[int, ...], **known: object) -> HeightResult:
    """Return a finished height whose last Walker Delta has so many planes."""
    design = FoundDesign(1200.0, "delta", 20 * num_planes, num_planes, 20, 0, 87.0, None, 0.1)
    kind = dataclasses.replace(
        not_searched_yet("delta"),
        designs=(design,),
        searched_to=400,
        planes_that_never_cover=never,
        is_finished=True,
    )
    return HeightResult(1200.0, (dataclasses.replace(kind, **known),), True, {})


@pytest.mark.parametrize(
    ("height_km", "last", "said"),
    [
        (1200.0, 7, "With 1 to 4 or 6 orbital planes, none"),
        (550.0, 11, "With 1 to 6, 8 or 10 orbital planes, none"),
    ],
)
def test_planes_between_those_that_never_cover_are_not_said_to_fail(
    height_km: float, last: int, said: str
) -> None:
    """Of 5 planes at 1200 km it is not proven. The page said "1 to 6 orbital planes" and "however many"."""
    never = tuple(
        number
        for number in range(1, last)
        if planes_never_cover(zone_of(NORTH), height_km * 1e3, family_of(NORTH, "delta"), number)
    )
    missing = sorted(set(range(1, last)) - set(never))
    assert missing and missing[0] > 1
    never_enough, others = search_words.fewer_planes(deltas(last, never))
    assert never_enough.startswith(said) and never_enough.endswith("however many satellites each holds.")
    assert f"{missing[-1]} orbital planes, none of those searched with up to 400 satellites" in others


def test_planes_are_listed_with_their_gaps() -> None:
    listed = {
        (1,): "1 orbital plane",
        (1, 2): "1 or 2 orbital planes",
        (1, 2, 4): "1, 2 or 4 orbital planes",
        (4, 5, 6): "4 to 6 orbital planes",
        (1, 2, 3, 5, 6, 8, 9, 10): "1 to 3, 5, 6 or 8 to 10 orbital planes",
    }
    assert {numbers: search_words.listed_planes(numbers) for numbers in listed} == listed


def undecided(kind: object, num_planes: int, elevation_deg: float) -> object:
    """Return what a search knows of a kind if nothing below an elevation could be decided for so many
    planes."""
    limits = [limit for limit in kind.answer.limits if limit.num_planes < num_planes]
    limits.append(PlaneLimit(num_planes, elevation_deg))
    return dataclasses.replace(kind, answer=dataclasses.replace(kind.answer, limits=tuple(limits)))


def test_a_line_of_elevations_is_called_the_best_only_if_it_is_proven(idle: TestClient) -> None:
    best = (24.99, dataclasses.replace(DELTA, num_planes=10))
    lines = [(19.58, dataclasses.replace(DELTA, num_planes=2, sats_per_plane=30)), best]
    proven = height_result(kind_result("delta", None, *lines))
    assert elevation_words.about_the_lines(proven).startswith("Each line is the best of those searched")
    in_doubt = height_result(undecided(kind_result("delta", None, *lines), 10, 25.4))
    said = elevation_words.about_the_lines(in_doubt)
    assert "is the best" not in said and "too close to call" in said

    form = {"use": "answers", "question": "elevation", "places": "Greenland", "arrangement": "delta"}
    job = idle.post("/searches", data=form).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    for height, labels in ((proven, ("the highest", "the fewest")), (in_doubt, ("the highest found",))):
        stopped(service, job, height)
        page = idle.get(job).text
        check_words_of_the_field(page)
        text = text_of(said_to_everybody(page))
        assert elevation_words.about_the_lines(height) in text
        assert set(labels) <= set(re.findall(r"<small>([\w ]+)</small>", page))
    assert "<small>the highest</small>" not in page


def test_the_best_of_the_other_kind_is_the_best_only_if_it_is_proven() -> None:
    delta, star = kind_result("delta", None, (24.99, DELTA)), kind_result("star", None, (22.54, STAR))
    said = elevation_words.comparison(height_result(delta, star))
    assert "The best Walker Star of those searched guarantees 22.54°." in said
    said = elevation_words.comparison(height_result(delta, undecided(star, 4, 23.0)))
    assert "The best Walker Star that was found guarantees 22.54°." in said


def test_the_time_that_is_announced_is_the_time_that_a_search_gets() -> None:
    """Before the search the page said 25.5 minutes, and while it ran 30."""
    large = {"places": "The whole Earth", "view": "blocked", "height": "low", "in_view": "own"}
    config = configuration_from(read_answers(large | {"min_satellites_in_view": "4"}))
    settings = ServerSettings(max_expected_minutes=1e9)
    said = about_limit(check_configuration(as_text(config), settings), settings)
    assert re.findall(r"([\d.]+) minutes", said) == ["25"] and settings.search_minutes == 25
    assert said.startswith("This search is so large that it will probably be stopped after 25 minutes")
    assert "finish" not in said
    public = load_settings(is_public=True)
    assert (public.search_minutes, public.max_minutes) == (8, 10)  # as docs/server.md says


def test_the_fewest_planes_are_called_so_only_if_fewer_never_cover(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    fewest = FoundDesign(1000.0, "delta", 45, 9, 5, 5, 75.4, None, 0.2)
    two = FoundDesign(1000.0, "delta", 68, 2, 34, 1, 80.0, None, 0.2)
    for never, labels in (((1,), ["the fewest", "the fewest"]), ((), ["the fewest", "the fewest found"])):
        (kind,) = deltas(2, never, designs=(fewest, two), searched_to=90).kinds
        in_folder_of(service, job, [kind])
        assert re.findall(r"<small>([\w ]+)</small>", idle.get(job).text) == labels


def test_undecided_layouts_are_not_said_to_fail_while_the_search_runs() -> None:
    """It said "none of those searched with up to 43 satellites is enough" of sizes with an open question."""
    layout = UndecidedLayout(4, 10, None)
    star = dataclasses.replace(not_searched_yet("star"), searched_to=43, undecided_layouts=(layout,))
    height = HeightResult(1000.0, (star,), False, {})
    (said,) = search_words.what_is_open(height, is_over=True)
    assert "too close to call" in said and "none of those searched with up to 43" not in said
    found = FoundDesign(1000.0, "delta", 30, 3, 10, 0, 75.0, None, 0.1)
    delta = dataclasses.replace(not_searched_yet("delta"), designs=(found,), searched_to=50)
    assert "too close to call" in search_words.comparison(HeightResult(1000.0, (delta, star), False, {}))


def test_a_higher_elevation_is_higher_or_not_suggested() -> None:
    settings = ServerSettings(max_expected_minutes=1e9)
    suggested = {
        deg: higher_elevation_after(QUESTION, deg, settings) for deg in (None, 20.39, 74.2, 79.5, 81.0)
    }
    assert {deg: one and one.number for deg, one in suggested.items()} == {
        None: 10,
        20.39: 25,
        74.2: 80,
        79.5: None,  # the next round number is above 80, the most that can be asked
        81.0: None,
    }


def test_more_satellites_than_can_be_asked_are_not_suggested() -> None:
    config = QUESTION.at_elevation(20.0)
    settings = ServerSettings()
    assert more_satellites_after(config, 45, settings).number == 60
    assert more_satellites_after(config, None, settings) is None
    for num_sats, why in ((10_001, "must be between 1 and 10,000"), (2_000, "has the time for up to about")):
        suggested = more_satellites_after(config, num_sats, settings)
        assert suggested.number is None
        assert suggested.limit.startswith(
            f"How good more than {num_sats} satellites would be cannot be asked"
        )
        assert why in suggested.limit


def result_page(idle: TestClient, *kinds: object, **asked: str) -> tuple[str, str]:
    """Return the address and the words of the page of a finished search that found this."""
    job = idle.post("/searches", data={"use": "answers", **asked}).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    in_folder_of(service, job, list(kinds))
    page = idle.get(job).text
    check_words_of_the_field(page)
    return job, text_of(said_to_everybody(page))


def test_a_result_says_for_which_orbits_it_holds_and_what_real_ones_cost(idle: TestClient) -> None:
    """The page said "This is proven" and no more, of a design that fails from 7 km lower."""
    holds = "This is proven. This holds for perfectly circular orbits of equal height, with every satellite"
    _, text = result_page(idle, by_hand.kind("delta", (45, 9), to=90, margin_deg=0.5))
    assert holds in text and "the radius of each footprint would be about 8.5 km smaller." in text
    assert "These satellites have about 55 km to spare." in text and "Ask for" not in text

    job, text = result_page(idle, by_hand.kind("delta", (45, 9), to=90, margin_deg=0.0132), places="Norway")
    assert holds in text
    assert "have only about 1.4 km to spare, so they would then leave gaps." in text
    assert "Ask for 20.2° instead, and the answer still keeps 20° if they fly that much lower." in text
    assert "Search for 20.2°" in text
    asked = idle.post(f"{job}/smallest", data={"min_elevation_deg": "20.2"}).url.path
    assert "min_elevation_deg = 20.2" in idle.get(f"/api{asked}").json()["configuration"]


def test_every_line_without_room_for_real_orbits_is_marked(idle: TestClient) -> None:
    """Of 68 satellites in 2 planes with a margin of 0.0003 degrees the page said nothing."""
    good = by_hand.kind("delta", (45, 9), to=90, margin_deg=0.5)
    bad = by_hand.kind("delta", (68, 2), to=90, margin_deg=0.000372)
    job, text = result_page(idle, dataclasses.replace(good, designs=good.designs + bad.designs))
    page = idle.get(job).text
    assert "<strong>68</strong>*" in page and "<strong>45</strong>*" not in page
    said = "* No room for real orbits, which rise and fall by some kilometres: if all satellites flew 7 km "
    assert text.count(said + "lower, this constellation would leave gaps.") == 1
    assert "These satellites have about 55 km to spare." in text and "Ask for" not in text  # the 45
    _, text = result_page(idle, good, places="Norway")
    assert "No room for real orbits" not in text


def test_the_marks_stand_at_every_orbit_height(idle: TestClient) -> None:
    job, _ = result_page(idle, by_hand.kind("delta", (45, 9), to=90, margin_deg=0.000372), height="compare")
    page = idle.get(job).text
    assert "<strong>45</strong> in 9*" in page
    assert text_of(page).count("* No room for real orbits") == 1  # below the table of the heights


@pytest.mark.parametrize(
    ("margin_km", "said"),
    [
        (8.441, "have only about 8.4 km to spare, so they would then leave gaps."),
        (8.449, "have just enough to spare."),
        (8.49, "have just enough to spare."),
        (8.51, "have about 8.5 km to spare."),
        (9.99, "have about 9.9 km to spare."),
        (10.99, "have about 10 km to spare."),
        (0.11, "have only about 0.1 km to spare, so they would then leave gaps."),
        (0.09, "have less than 0.1 km to spare, so they would then leave gaps."),
    ],
)
def test_what_is_lost_is_rounded_up_and_what_is_spare_down(margin_km: float, said: str) -> None:
    """8.4445 km are lost at 1000 km and 20 degrees."""
    margin_deg = float(np.degrees(margin_km * 1e3 / EARTH_RADIUS_EQUATOR_m))
    found = by_hand.search(by_hand.height(by_hand.kind("delta", (45, 9), to=90, margin_deg=margin_deg)))
    text = what_it_holds_for(found.smallest, found.config, found.has_room)
    assert "would be about 8.5 km smaller." in text and said in text


def test_what_was_searched_agrees_with_the_sentence_below_the_table() -> None:
    """It said "any number of satellites in each" and "none of those searched with up to 964"."""
    limited = by_hand.height(by_hand.kind("delta", (45, 9), to=90))
    complete = by_hand.height(by_hand.kind("delta", (45, 9), to=90, at_any_size=True), height_km=1200.0)
    (said,) = search_words.searched(by_hand.search(limited, kind="delta"))
    assert "up to 90 satellites in all" in said and "any number of satellites" not in said
    assert "with up to 90 satellites" in search_words.fewer_planes(limited)[0]
    (said,) = search_words.searched(by_hand.search(complete, kind="delta"))
    assert "any number of satellites in each" in said
    *_, sizes = search_words.searched(by_hand.search(limited, complete))
    assert sizes == "From 1000 km: up to 90 satellites in all; from 1200 km: any number of satellites."
    running = by_hand.height(by_hand.kind("delta", (45, 9), to=60, is_finished=False))
    assert "as many satellites as the time allowed" in search_words.searched(by_hand.search(running))[0]


def test_the_way_to_the_other_question_names_what_was_searched() -> None:
    found = by_hand.search(by_hand.height(by_hand.kind("delta", (45, 9), to=90)))
    said = search_words.smallest_for(found)
    assert said.startswith("The smallest constellation of those searched has 45 satellites for 20°.")
    assert "With clearly more, they can stand higher" in said
    limited = dataclasses.replace(found.config, kind="delta", max_num_planes=9)
    assert "The smallest Walker Delta of those searched, with at most 9 orbital planes, has 45" in (
        search_words.smallest_for(dataclasses.replace(found, config=limited))
    )
    in_doubt = by_hand.search(by_hand.height(by_hand.kind("delta", (45, 9), to=90, undecided=[(44, 4)])))
    assert search_words.smallest_for(in_doubt).startswith("You have found 45 satellites for 20°.")


def test_far_fewer_planes_for_a_few_more_satellites_are_named_first(idle: TestClient) -> None:
    _, text = result_page(idle, by_hand.kind("delta", (482, 241), (483, 23), (504, 21), to=964))
    headline = text.index("With 1 satellite more, 483 in all, 23 orbital planes are enough instead of 241.")
    assert headline < text.index("This is proven")
    _, text = result_page(idle, by_hand.kind("delta", (45, 9), (52, 4), to=90), places="Norway")
    assert "are enough instead of" not in text


def test_a_question_that_this_website_does_not_take_is_not_left_out_silently(idle: TestClient) -> None:
    _, text = result_page(idle, by_hand.kind("delta", (2000, 40), to=4000))
    assert "How good more than 2000 satellites would be cannot be asked here." in text
    assert "has the time for up to about" in text and "How good can" not in text
    too_high = higher_elevation_after(QUESTION, 79.5, ServerSettings())
    assert too_high.number is None
    assert too_high.limit == (
        "How many satellites it takes for 85° cannot be asked here. The minimum elevation must be between 0 "
        "and 80."
    )
