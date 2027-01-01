"""What a running search says of how far it is, and what the page of a looked-at design says first."""

import dataclasses
import re

import pytest
from fastapi.testclient import TestClient

from tests.web.test_best_elevation_page import height_result, stopped
from tests.web.test_best_elevation_page import kind_result as elevation_result
from tests.web.test_pages import anna, data, grid, idle, run, said_to_everybody, search, text_of
from tests.web.test_search_page import DELTA, STAR, in_folder_of, kind_result

__all__ = ["anna", "data", "grid", "idle", "search"]
"""The fixtures of test_pages.py."""

MOMENTS = {
    "the other kind has not begun": (
        [kind_result("delta", 0), kind_result("star", 43)],
        "The answer is the first number that is enough.",
    ),
    "one kind alone": (
        [kind_result("delta", 43)],
        "Checked up to 43 satellites. The answer is the first number that is enough.",
    ),
    "a number that can improve": (
        [kind_result("delta", 41), kind_result("star", 52, STAR)],
        "Checked up to 41 satellites. The answer is the first number that is enough, 52 at the latest.",
    ),
    "fewer planes": (
        [kind_result("delta", 47, DELTA), kind_result("star", 66, STAR)],
        "Every smaller number of satellites is checked. For fewer orbital planes it goes on up to 90 "
        "satellites at the latest.",
    ),
}


@pytest.mark.parametrize("moment", MOMENTS)
def test_a_running_search_says_how_far_it_is_and_where_it_ends(idle: TestClient, moment: str) -> None:
    kinds, said = MOMENTS[moment]
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    in_folder_of(service, job, kinds)
    text = text_of(said_to_everybody(idle.get(job).text))
    assert said in text
    assert ("Checked up to" in text) == ("Checked up to" in said)
    # The time is the one that the first page and the result name, and not that of the whole job.
    assert "The search is stopped after 25 minutes at the latest" in text and "30 minutes" not in text


@pytest.mark.parametrize("question", ["satellites", "elevation"])
def test_a_running_search_says_proven_only_with_what_it_holds_for(idle: TestClient, question: str) -> None:
    """The finished result said so, and the page before it did not."""
    job = idle.post("/searches", data={"use": "answers", "question": question}).url.path
    service = idle.app.state.service
    service.store.take_next()
    if question == "satellites":
        in_folder_of(service, job, [kind_result("delta", 41), kind_result("star", 52, STAR)])
    else:
        stopped(service, job, height_result(elevation_result("delta", 6, (19.58, DELTA)), is_finished=False))
    while_it_runs = idle.get(job).text
    service.store.finish(job.rpartition("/")[2], "failed", "Stopped.")
    for page in (while_it_runs, idle.get(job).text):
        text = text_of(said_to_everybody(page))
        assert text.count("This holds for perfectly circular orbits of equal height, with every") == 1


def test_a_search_over_several_heights_says_how_many_are_finished(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers", "height": "compare"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    in_folder_of(service, job, [kind_result("delta", 41), kind_result("star", 52, STAR)])
    text = text_of(idle.get(job).text)
    assert "0 of 8 orbit heights are finished. At 1000 km: Checked up to 41 satellites." in text


def test_the_search_for_an_elevation_says_how_many_planes_it_has_checked(idle: TestClient) -> None:
    form = {"use": "answers", "question": "elevation", "num_sats": "60", "arrangement": "delta"}
    job = idle.post("/searches", data=form).url.path
    service = idle.app.state.service
    service.store.take_next()
    two_planes = dataclasses.replace(DELTA, num_planes=2, sats_per_plane=30)
    stopped(service, job, height_result(elevation_result("delta", 6, (19.58, two_planes)), is_finished=False))
    assert "Checked up to 6 orbital planes. It goes up to 60 orbital planes." in text_of(idle.get(job).text)


def test_a_looked_at_design_begins_with_what_is_proven(
    anna: TestClient, search: str, grid: str, idle: TestClient
) -> None:
    """It read like one sampled day: "followed for 24 hours ... 100 % of the time"."""
    for found_by in (search, grid):
        page = text_of(anna.get(run(anna, f"{found_by}/simulate", {"orbit_height_km": "1000"})).text)
        said = "at every place from 54.6° north to 57.8° north. This is proven. This holds for "
        said += "perfectly circular orbits of equal height, with every satellite working. To see what that"
        assert said in page and page.index("This is proven") < page.index("100 % of the time")
        assert "followed for a day, above 600 places" in page
        assert re.search(r"minimum elevation 10°: a day with \d+ orbital planes?", page)
        assert "km followed" not in page


def test_a_simulation_of_ones_own_claims_no_proof(anna: TestClient, search: str) -> None:
    looked_at = run(anna, f"{search}/simulate", {"orbit_height_km": "1200"})
    text = anna.get(f"/api{looked_at}").json()["configuration"]
    text = text.replace("duration_s = 86400.0", "duration_s = 600.0")
    page = text_of(said_to_everybody(anna.get(run(anna, "/searches", {"use": "text", "text": text})).text))
    assert "proven" not in page and "followed for 10 minutes." in page
    assert ": 10 minutes with " in page
