"""A visitor asks for at least two satellites in view: every page and command of the answer is about two."""

import json
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import wait_until
from tests.web.test_pages import SETTINGS, check_words_of_the_field, run, said_to_everybody, text_of
from walkersim.web.app import create_app

ANSWERS = {"use": "answers", "places": "Denmark", "view": "open", "in_view": "two"}
FEW = {"most_rings": "6", "most_per_ring": "12", "num_tilts": "19"}
ABOUT_ONE = re.compile(
    r"\ba satellite (?:that|in view|is high|at the)|without (?:one|a satellite|any)\b"
    r"|at least one\b|only one\b|no satellite\b|has none|the highest one|always one\b|below 1\b"
    r"|fewer than one\b|with a satellite",
    re.IGNORECASE,
)
"""What a page says that thinks of one satellite."""


@pytest.fixture(scope="module")
def visitor(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path_factory.mktemp("twice"), SETTINGS)) as client:
        yield client


@pytest.fixture(scope="module")
def pages(visitor: TestClient) -> dict[str, str]:
    """The addresses of all jobs that come from one search for two satellites at two heights."""
    heights = {"height": "own", "lowest_km": "1000", "highest_km": "1200", "num_heights": "2"}
    search = run(visitor, "/searches", ANSWERS | FEW | heights)
    small = {
        "num_planes": "4",
        "sats_per_plane": "8",
        "inclination_deg": "65",
        "phasing": "0",
        "kind": "delta",
    }
    jobs = {
        "search": search,
        "miss": run(visitor, f"{search}/nearest-miss", {}),
        "explanation": run(visitor, f"{search}/explain", {"orbit_height_km": "1000"} | small),
        "simulation": run(visitor, f"{search}/simulate", {"orbit_height_km": "1000"}),
    }
    assert visitor.post(f"{search}/figures").status_code == 200
    jobs["figures"] = visitor.post(f"/api{search}/figures").json()["page"]
    wait_until(lambda: visitor.get(f"/api{jobs['figures']}").json()["state"] == "done", 60)
    return jobs


def test_no_page_speaks_of_one_satellite(visitor: TestClient, pages: dict[str, str]) -> None:
    for name, address in pages.items():
        page = visitor.get(address).text
        main = text_of(page.partition("<main")[2].partition("</main>")[0])
        assert not ABOUT_ONE.search(main), (name, ABOUT_ONE.search(main))
        assert "at least 2 satellites in view" in text_of(page), name
        assert "at least 2 satellites in view" in page.partition("<title>")[2].partition("</title>")[0]
    assert "Denmark, minimum elevation 10°, at least 2 satellites in view" in text_of(
        visitor.get("/queue").text
    )


def test_every_word_of_the_field_leads_to_its_entry(visitor: TestClient, pages: dict[str, str]) -> None:
    for name in ("search", "miss", "simulation"):  # the others print what the program says to engineers
        check_words_of_the_field(visitor.get(pages[name]).text)


def test_the_answer_says_what_was_asked(visitor: TestClient, pages: dict[str, str]) -> None:
    said = text_of(said_to_everybody(visitor.get(pages["search"]).text))
    assert "At every moment, at least 2 of them have an elevation of 10° or more, at every place" in said
    assert "leaves some place with fewer than 2 satellites in view at some moment" in said
    assert "A place in orange has fewer than 2 on average" in said
    designs = visitor.get(f"/api{pages['search']}").json()
    assert designs["min_satellites_in_view"] == 2
    assert {design["min_satellites_in_view"] for design in designs["designs"]} == {2}


def test_the_nearest_miss_is_about_the_second_highest(visitor: TestClient, pages: dict[str, str]) -> None:
    page = visitor.get(pages["miss"]).text
    said = text_of(said_to_everybody(page))
    assert "has 2 satellites that are high enough. The second highest one is" in said
    assert "The purple points have fewer than 2 satellites high enough in the sky" in said
    miss = visitor.get(f"{pages['miss']}/files/pictures/nearest_miss.json").json()
    assert miss["min_satellites_in_view"] == 2 and miss["best_elevation_deg"] < 10


def test_the_day_with_a_design_is_about_two(visitor: TestClient, pages: dict[str, str]) -> None:
    said = text_of(said_to_everybody(visitor.get(pages["simulation"]).text))
    assert "Always at least 2 satellites in view" in said
    assert re.search(r"Every place that was followed had at least [2-9] satellites at the minimum", said)
    summary = visitor.get(f"{pages['simulation']}/files/result/summary.json").json()["summary"]
    assert summary["min_visible_satellites"] >= 2


def test_every_picture_is_drawn_for_two(visitor: TestClient, pages: dict[str, str]) -> None:
    drawn = []
    for address in pages.values():
        for file in visitor.get(f"/api{address}").json()["files"]:
            if file.endswith(".png"):
                record = visitor.get(file.replace(".png", ".json")).json()
                drawn.append(Path(file).stem)
                is_for_two = "--min-satellites-in-view 2" in record[
                    "command"
                ] or '"min_satellites_in_view": 2' in (json.dumps(record["config"]))
                assert is_for_two or drawn[-1] in SHOW_NO_NUMBER, file
    assert {"Globe", "Gap", "Map_Mean_Sats", "Map_Min_Sats", "Map_Coverage_Prob"} <= set(drawn)


SHOW_NO_NUMBER = ("Map_UE_Distribution", "Elevation_distribution", "nadir_steering_distribution")
"""Figures that are the same whatever is needed: the places, and the satellite that serves."""


def test_the_first_page_asks_and_a_job_that_is_changed_keeps_the_answer(
    visitor: TestClient, pages: dict[str, str]
) -> None:
    page = visitor.get("/").text
    assert "How many satellites must always be in view?" in text_of(page)
    chosen = r'name="in_view" value="(\w+)" checked'
    assert re.findall(chosen, page) == ["one"]
    assert "min_satellites_in_view" not in re.search(r"<textarea.*?</textarea>", page, re.DOTALL)[0]
    again = visitor.get(f"/?job={pages['search'].rpartition('/')[2]}").text
    assert re.findall(chosen, again) == ["two"]
    assert "min_satellites_in_view = 2" in again


def test_the_question_and_the_text_follow_each_other(visitor: TestClient) -> None:
    made = visitor.post("/two-views", data=ANSWERS).json()
    assert tomllib.loads(made["text"])["min_satellites_in_view"] == 2
    three = made["text"].replace("min_satellites_in_view = 2", "min_satellites_in_view = 3")
    back = visitor.post("/two-views", data={"changed": "text", "text": three, "places": "Denmark"}).json()
    assert (back["answers"]["in_view"], back["answers"]["min_satellites_in_view"]) == ("own", 3)


def test_a_script_can_ask_for_two(visitor: TestClient) -> None:
    text = visitor.post("/two-views", data=ANSWERS | FEW).json()["text"]
    new = visitor.post("/api/jobs", json={"configuration": text, "places": ["Denmark"]})
    assert new.status_code == 201 and new.json()["min_satellites_in_view"] == 2
    sampled = text.replace('verification = "exact"', 'verification = "sampled"')
    assert visitor.post("/api/jobs", json={"configuration": sampled}).status_code == 422


def test_a_search_for_two_without_an_answer_says_so(visitor: TestClient) -> None:
    few = {"most_rings": "2", "most_per_ring": "3", "num_tilts": "7"}
    said = text_of(visitor.get(run(visitor, "/searches", ANSWERS | few)).text)
    assert "has a coverage gap, a place and moment with fewer than 2 satellites in view, from" in said
    assert "or if fewer than 2 have to be in view at once" in said
