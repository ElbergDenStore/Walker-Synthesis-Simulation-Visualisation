"""What a running search says of how far it is, and what the page of a looked-at design says first."""

import dataclasses
import json
import re

import pytest
from fastapi.testclient import TestClient

from tests.web.test_best_elevation_page import height_result, stopped
from tests.web.test_best_elevation_page import kind_result as elevation_result
from tests.web.test_pages import anna, data, grid, idle, run, said_to_everybody, search, text_of
from tests.web.test_search_page import DELTA, STAR, in_folder_of, kind_result
from walkersim.synthesis.best_elevation.result_files import read_search as read_elevations
from walkersim.synthesis.best_elevation.result_files import write_designs as write_elevations
from walkersim.synthesis.smallest.result_files import read_search, write_designs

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
    "the other kind is above the smallest number and has none yet": (
        [kind_result("delta", 130), kind_result("star", 52, STAR)],
        "Every smaller number of satellites is checked. Now it looks for the smallest Walker Delta.",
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
    assert ("The search goes on for constellations with fewer" in text) == ("For fewer orbital" in said)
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


def test_the_search_for_an_elevation_has_no_more_planes_than_satellites(idle: TestClient) -> None:
    """With 10 satellites and up to 25 planes allowed it said that it goes up to 25."""
    form = {"question": "elevation", "num_sats": "10", "arrangement": "delta", "planes": "own"}
    job = idle.post("/searches", data={"use": "answers", "most_planes": "25"} | form).url.path
    assert "max_num_planes = 25" in idle.get(f"/api{job}").json()["configuration"]
    service = idle.app.state.service
    service.store.take_next()
    stopped(service, job, height_result(elevation_result("delta", 6), is_finished=False))
    assert "Checked up to 6 orbital planes. It goes up to 10 orbital planes." in text_of(idle.get(job).text)


def test_a_looked_at_design_begins_with_what_is_proven(
    anna: TestClient, search: str, grid: str, idle: TestClient
) -> None:
    """It read like one sampled day: "followed for 24 hours ... 100 % of the time"."""
    for found_by in (search, grid):
        page = text_of(anna.get(run(anna, f"{found_by}/simulate", {"orbit_height_km": "1000"})).text)
        said = "at every place from 54.6° north to 57.8° north. This is proven. This holds for "
        said += (
            "perfectly circular orbits of equal height, with every satellite working. Real orbits rise and"
        )
        assert said in page and page.index("This is proven") < page.index("100 % of the time")
        assert "These satellites have " in page and "To see what that looks like, the satellites" in page
        assert "followed for a day, above 600 places" in page
        assert re.search(r"minimum elevation 10°: a day with \d+ orbital planes?", page)
        assert "km followed" not in page


def looked_at(idle: TestClient, job: str, num_planes: int) -> str:
    """Return the words of the page on which a visitor looks at one line of a finished search."""
    service = idle.app.state.service
    form = {"orbit_height_km": "1000", "num_planes": str(num_planes)}
    followed = idle.post(f"{job}/simulate", data=form).url.path
    service.store.take_next()
    service.store.finish(followed.rpartition("/")[2], "done")
    folder = service.storage.folder_of(followed.rpartition("/")[2]) / "result"
    folder.mkdir(parents=True)
    summary = {"worst_coverage_pct": 100.0, "mean_coverage_pct": 100.0, "longest_gap_s": 0.0}
    summary |= {"min_visible_satellites": 1, "mean_visible_satellites": 2.5}
    (folder / "summary.json").write_text(json.dumps({"summary": summary}), encoding="utf-8")
    return text_of(said_to_everybody(idle.get(followed).text))


def test_a_looked_at_line_without_room_for_real_orbits_says_so(idle: TestClient) -> None:
    """It said "This is proven" of 68 satellites in 2 planes that have 41 metres to spare."""
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    two_planes = dataclasses.replace(
        DELTA, num_sats=68, num_planes=2, sats_per_plane=34, phasing=0, margin_deg=0.000372
    )
    nine_planes = dataclasses.replace(DELTA, margin_deg=0.2)
    kinds = [kind_result("delta", 90, nine_planes, two_planes, is_finished=True)]
    in_folder_of(service, job, kinds)
    write_designs(read_search(service.storage.folder_of(job.rpartition("/")[2]) / "result"))
    said = looked_at(idle, job, 2)
    assert "less than 0.1 km to spare, so they would then leave gaps." in said
    assert "Ask for 20.2° instead, and the answer still keeps 20° if they fly that much lower." in said
    said = looked_at(idle, job, 9)
    assert "These satellites have about 22 km to spare." in said and "Ask for" not in said


def test_a_looked_at_line_of_elevations_says_what_real_orbits_cost(idle: TestClient) -> None:
    form = {"use": "answers", "question": "elevation", "arrangement": "delta"}
    job = idle.post("/searches", data=form).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    stopped(service, job, height_result(elevation_result("delta", None, (20.43, DELTA))))
    found = read_elevations(service.storage.folder_of(job.rpartition("/")[2]) / "result")
    write_elevations(found)
    said = looked_at(idle, job, DELTA.num_planes)
    lost = "If all satellites flew 7 km lower, the 20.43° would be about 0.16° less."  # of 0.155
    assert lost in said


def test_a_simulation_of_ones_own_claims_no_proof(anna: TestClient, search: str) -> None:
    looked_at = run(anna, f"{search}/simulate", {"orbit_height_km": "1200"})
    text = anna.get(f"/api{looked_at}").json()["configuration"]
    text = text.replace("duration_s = 86400.0", "duration_s = 600.0")
    page = text_of(said_to_everybody(anna.get(run(anna, "/searches", {"use": "text", "text": text})).text))
    assert "proven" not in page and "followed for 10 minutes." in page
    assert ": 10 minutes with " in page
