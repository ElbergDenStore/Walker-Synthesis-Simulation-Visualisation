"""Sentences that say what no constellation does, in the two commands and on the pages.

They are true of those that were searched only. So each says so, the main ones name every limit that was set,
and none of them denies what could not be decided. Every combination of limits is read here.
"""

import dataclasses
import itertools
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.test_best_elevation_page import DELTA, FEWER, STAR, height_result, kind_result, stopped
from tests.web.test_pages import check_words_of_the_field, idle, said_to_everybody, text_of
from walkersim.config import BestElevationConfig
from walkersim.plotting.plain_words import ARRANGEMENTS, TERMS
from walkersim.synthesis.best_elevation import report as elevation_report
from walkersim.synthesis.best_elevation.command import find_best_elevation
from walkersim.synthesis.best_elevation.search import PlaneLimit
from walkersim.synthesis.best_elevation.search_result import BestElevationResult, HeightResult, KindResult
from walkersim.synthesis.smallest import report as smallest_report
from walkersim.synthesis.smallest import search_result
from walkersim.synthesis.smallest.found_design import UndecidedLayout
from walkersim.synthesis.smallest.meaning import meaning
from walkersim.synthesis.smallest.open_questions import what_is_open
from walkersim.synthesis.smallest.those_searched import NAMES, one_searched
from walkersim.web import elevation_words, search_words
from walkersim.web.configuration_text import configuration_of

__all__ = ["idle"]
"""The fixture of test_pages.py: a server whose jobs do not run."""

DENIES = re.compile(r"\b(?:no|none|nothing|cannot|not enough|never)\b", re.IGNORECASE)
SAYS_OF_WHICH = re.compile(r"searched|was found|could not be decided|too close to call")
NEVER_ENOUGH = "no number of satellites is enough"
"""Begins an answer whose next sentence says for which constellations."""
COMBINATIONS = list(
    itertools.product((None, 3), ((0.0, 90.0), (30.0, 80.0)), ("delta", "star", "both"), (False, True))
)
"""A limit of planes or not, a limit of inclinations or not, the kind, and whether something is undecided."""


def config_with(max_num_planes: int | None, inclinations: tuple, kind: str) -> BestElevationConfig | None:
    """Return a question with these limits, or None for a Star, which is polar, with other inclinations."""
    if kind == "star" and inclinations != (0.0, 90.0):
        return None
    return BestElevationConfig(
        kind=kind,
        orbit_heights_km=(1000.0,),
        latitude_range_deg=(59.8, 83.6),
        num_sats=60,
        max_num_planes=max_num_planes,
        inclination_range_deg=inclinations,
    )


def assert_honest(said: str, config: BestElevationConfig, names_limits: bool = True) -> None:
    """Check every sentence of a text that denies something, and that the text names the limits."""
    for sentence in re.split(r"(?<=[.:;])\s+", said):
        if DENIES.search(sentence) and NEVER_ENOUGH not in sentence.lower():
            assert SAYS_OF_WHICH.search(sentence), sentence
    if not names_limits:
        return
    if config.max_num_planes is not None:
        assert "at most 3 orbital planes" in said, said
    if config.has_inclination_limit:
        assert re.search(r"an inclination of 30 to 80(?:°| degrees)", said), said
    if config.kind != "both":
        assert f"Walker {config.kind.capitalize()}" in said, said


def elevations(config: BestElevationConfig, is_undecided: bool) -> dict[str, HeightResult]:
    """Return results with a best design of fewer satellites, with nothing at all, and of a stopped search."""

    def known(kind: str, settled: int | None, *designs: tuple) -> KindResult:
        made = kind_result(kind, settled, *designs)
        if not is_undecided:
            return made
        last = made.answer.limits[-1]
        higher = dataclasses.replace(last, elevation_deg=last.elevation_deg + 0.5)
        limits = (*made.answer.limits[:-1], higher)
        return dataclasses.replace(made, answer=dataclasses.replace(made.answer, limits=limits))

    best = {"delta": (20.0, dataclasses.replace(FEWER, kind="delta")), "star": (22.5, FEWER)}
    found = height_result(*(known(kind, None, best[kind]) for kind in config.kinds))
    nothing = height_result(*(known(kind, None) for kind in config.kinds))
    return {
        "none of exactly so many": dataclasses.replace(
            found, uses_all=None, none_that_uses_all_reaches_deg=0.5 if is_undecided else 0.0
        ),
        "nothing": nothing,
        "stopped": height_result(*(known(kind, 2) for kind in config.kinds), is_finished=False),
    }


@pytest.mark.parametrize(("most", "inclinations", "kind", "is_undecided"), COMBINATIONS)
def test_the_highest_elevation(
    most: int | None, inclinations: tuple, kind: str, is_undecided: bool, tmp_path: Path
) -> None:
    config = config_with(most, inclinations, kind)
    if config is None:
        return
    for name, height in elevations(config, is_undecided).items():
        search = BestElevationResult(tmp_path, config, (height,))
        printed = elevation_report.answer(config, height)
        assert_honest(printed, config)
        assert_honest(elevation_report.tables(search), config, names_limits=False)
        if name == "stopped":
            shown = [elevation_words.only_these(config), *elevation_words.what_is_open(height, is_over=True)]
        elif name == "nothing":
            shown = [elevation_words.too_few(height, config)]
            heading = elevation_words.heading_without_answer(search)
            has_limits = most is not None or kind != "both" or inclinations != (0.0, 90.0)
            assert (heading == "60 satellites are not enough") == (not has_limits and not is_undecided)
        else:
            shown = [
                elevation_words.nothing_reaches(height, config),
                elevation_words.with_all(height, config),
                elevation_words.comparison(height),
                *elevation_words.fewer_planes(height, config),
            ]
        assert_honest(" ".join(shown), config)
        for said in (printed, " ".join(shown)):
            if is_undecided and name != "stopped":
                assert re.search("could not be decided|too close to call", said), said
                assert not re.search(r"No [^.]*exactly 60[^.]* keeps", said), said


@pytest.mark.parametrize(("most", "inclinations", "kind", "is_undecided"), COMBINATIONS)
def test_the_fewest_satellites(
    most: int | None, inclinations: tuple, kind: str, is_undecided: bool, tmp_path: Path
) -> None:
    limited = config_with(most, inclinations, kind)
    if limited is None:
        return
    config = limited.at_elevation(20.0)
    layouts = (UndecidedLayout(3, 9, None),) if is_undecided else ()

    def known(kind: str, *designs: object, is_finished: bool = True) -> search_result.KindResult:
        return search_result.KindResult(
            kind,
            designs,
            9,
            120,
            (1,),
            layouts,
            5,
            1.0,
            is_finished=is_finished,
            is_complete_at_any_size=False,
        )

    best = {"delta": dataclasses.replace(DELTA, num_sats=64, num_planes=4), "star": STAR}
    for designs_of, is_finished in ((best, True), ({}, True), (best, False), ({}, False)):
        kinds = tuple(
            known(one, *([designs_of[one]] if designs_of else []), is_finished=is_finished)
            for one in config.kinds
        )
        height = search_result.HeightResult(1000.0, kinds, True, {})
        search = search_result.SmallestSearchResult(tmp_path, config, (height,))
        printed = [smallest_report.tables(search), meaning(search), *what_is_open(search)]
        printed += [smallest_report.first_answer(1000.0, one) for one in kinds]
        assert_honest("\n".join(printed), limited, names_limits=not designs_of and not is_undecided)
        shown = [search_words.only_these(config), *search_words.what_is_open(height, is_over=True)]
        shown += [f"No {search_words.every_one(config, 45)} is enough."]
        if designs_of:
            shown += [search_words.comparison(height), search_words.about_the_choice(height)]
            shown += search_words.fewer_planes(height)
            shown += [search_words.whether_fewer(search)]
        fewer = search_words.fewer_are_not_enough(config)
        assert (fewer == "Fewer are not enough") == (not search_words.has_limits(config))
        assert_honest(" ".join(shown), limited)


def test_the_commands_use_the_words_of_the_pages() -> None:
    config = config_with(3, (30.0, 80.0), "both")
    assert NAMES == ARRANGEMENTS
    assert one_searched(config).startswith(f"{TERMS.constellation} of those searched")
    assert f"{TERMS.orbital_plane}s" in one_searched(config) and TERMS.inclination in one_searched(config)


def test_the_page_names_the_limit_that_is_the_reason(idle: TestClient) -> None:
    """Of 97 satellites in at most 3 planes the best has 96, and 97 of them do nothing. In 97 planes they
    keep 27 degrees, and the page said that 97 cannot be arranged."""
    asked = {"use": "answers", "question": "elevation", "num_sats": "97"}
    asked |= {"places": "", "south_deg": "54.583", "north_deg": "83.667", "planes": "three"}
    job = idle.post("/searches", data=asked).url.path
    service = idle.app.state.service
    number = job.rpartition("/")[2]
    service.store.take_next()
    folder = service.storage.folder_of(number) / "result"
    config = configuration_of(idle.get(f"/api{job}").json()["configuration"])
    find_best_elevation(config, folder, num_threads=1)
    service.store.finish(number, "done")
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert "18.14° above the horizon" in text and "cannot be arranged" not in text
    assert (
        "The best one needs only 96 of your 97 satellites. No constellation of those searched, with exactly "
        "97 satellites and at most 3 orbital planes, always keeps a satellite above the horizon." in text
    )
    assert "If all satellites flew 7 km lower, the 18.14° would be about 0.15° less." in text
    check_words_of_the_field(page)


def test_a_stop_while_exactly_so_many_are_open_leaves_the_answer_standing(idle: TestClient) -> None:
    job = idle.post(
        "/searches", data={"use": "answers", "question": "elevation", "places": "Greenland"}
    ).url.path
    service = idle.app.state.service
    service.store.take_next()
    height = height_result(kind_result("delta", None), kind_result("star", None, (22.5, FEWER)))
    stopped(service, job, dataclasses.replace(height, uses_all=None, is_finished=False))
    text = text_of(said_to_everybody(idle.get(job).text))
    assert "a higher answer may still come" not in text
    assert "The answer is found. Now it looks at what exactly 60 satellites can do." in text
    service.store.finish(job.rpartition("/")[2], "done")
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert "No constellation of those searched, with at most 60 satellites, guarantees 22.51°." in text
    assert "What exactly 60 satellites can do is open: the search ended after" in text
    assert "more may be possible" not in text
    check_words_of_the_field(page)


def test_planes_without_a_line_of_their_own_are_named_if_they_are_undecided() -> None:
    deltas = kind_result("delta", None, (19.58, dataclasses.replace(DELTA, num_planes=2)), (24.99, DELTA))
    limits = (PlaneLimit(0, 0.0), PlaneLimit(2, 19.59), PlaneLimit(3, 20.86), PlaneLimit(10, 25.0))
    deltas = dataclasses.replace(deltas, answer=dataclasses.replace(deltas.answer, limits=limits))
    height = height_result(deltas)
    said = elevation_words.fewer_planes(height, config_with(None, (0.0, 90.0), "delta"))
    assert said[-1].startswith("With up to 3 orbital planes, none of those searched guarantees 20.86°. What")
    assert len(said) == 2  # and nothing of the other lines, whose two sides are a step apart
