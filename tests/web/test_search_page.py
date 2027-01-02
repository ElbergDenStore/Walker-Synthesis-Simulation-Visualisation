"""The page of a search: the choice between satellites and planes, what is proven while it runs and when its
time is over, and the limit of planes, whoever set it."""

import dataclasses
import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import SMALL_SEARCH
from tests.web.test_pages import (
    QUICK,
    REPOSITORY,
    SETTINGS,
    anna,
    check_words_of_the_field,
    data,
    designs_of,
    idle,
    run,
    said_to_everybody,
    search,
    text_of,
)
from walkersim.synthesis.smallest.found_design import FoundDesign, UndecidedLayout
from walkersim.synthesis.smallest.result_files import (
    HeightResult,
    KindResult,
    not_searched_yet,
    read_search,
    write_designs,
    write_height,
)
from walkersim.web.app import create_app
from walkersim.web.service import Service
from walkersim.web.settings import ServerSettings

__all__ = ["anna", "data", "idle", "search"]
"""The fixtures of test_pages.py: a server that works with one finished search, and one that does not work."""


def test_the_choice_between_satellites_and_planes_is_shown_and_each_can_be_looked_at(
    anna: TestClient, search: str
) -> None:
    designs = designs_of(anna, search, 1200)
    assert len(designs) >= 2
    page = anna.get(search).text
    table = text_of(page.partition("Fewer satellites, or fewer")[2].partition("</table>")[0])
    for design in designs:
        assert f"{design['num_planes']} with {design['sats_per_plane']} each" in table
    assert table.count("Look at it") == len(designs) - 1
    assert "takes rocket launches of its own" in table

    last = designs[-1]
    form = {"orbit_height_km": str(last["orbit_height_km"]), "num_planes": str(last["num_planes"])}
    looked_at = run(anna, f"{search}/simulate", form)
    shown = text_of(anna.get(looked_at).text)
    planes = "orbital plane" if last["num_planes"] == 1 else "orbital planes"
    assert f"{last['num_sats']} satellites in {last['num_planes']} {planes}" in shown
    assert "for 100 % of the time" in shown
    refused = anna.post(f"{search}/simulate", data=form | {"num_planes": "77"})
    assert refused.status_code == 422 and "has found no such design" in text_of(refused.text)


def test_a_search_over_several_heights_shows_both_ends_of_the_choice_at_each(
    anna: TestClient, search: str
) -> None:
    page = text_of(anna.get(search).text)
    for height_km in (1000, 1200):
        first, *others = designs_of(anna, search, height_km)
        last = f"{others[-1]['num_sats']} in {others[-1]['num_planes']}" if others else "the same"
        assert f"{height_km} km {first['num_sats']} in {first['num_planes']} {last}" in page
    assert "Satellites needed at each orbit height" in page


def test_a_walker_star_alone_has_a_result_page_too_and_every_design_of_it(anna: TestClient) -> None:
    job = run(anna, "/searches", QUICK | {"arrangement": "star"})
    page = text_of(anna.get(job).text)
    assert "Only Walker Stars were searched." in page and "cannot be shown" not in page
    star = designs_of(anna, job, 1000)[0]
    form = {name: str(star[name]) for name in ("orbit_height_km", "num_planes", "inclination_deg")}
    form |= {"sats_per_plane": str(star["sats_per_plane"]), "kind": "star"}
    spacing = {"plane_spacing_deg": str(star["plane_spacing_deg"])}
    explained = run(anna, f"{job}/explain", form | spacing | {"phasing": str(star["phasing"])})
    assert "Covers the region" in text_of(anna.get(explained).text)
    refused = anna.post(f"{job}/explain", data=form)
    assert refused.status_code == 422 and "angle between neighbouring planes" in text_of(refused.text)
    assert anna.post(f"{job}/explain", data=form | {"kind": "delta", "phasing": "0"}).status_code == 422


def kind_result(kind: str, searched_to: int, *designs: FoundDesign, is_finished: bool = False) -> KindResult:
    """Return what a search knows of one kind of constellation, as it writes it while it runs."""
    known = not_searched_yet(kind)
    return dataclasses.replace(known, designs=designs, searched_to=searched_to, is_finished=is_finished)


STAR = FoundDesign(1000.0, "star", 52, 4, 13, 2.0, 90.0, 46.49, 0.2)


DELTA = FoundDesign(1000.0, "delta", 45, 9, 5, 5, 75.4, None, 0.2)


RUNNING = {
    "nothing yet": (
        [kind_result("delta", 0), kind_result("star", 43)],
        [
            "Walker Stars: none of those searched with up to 43 satellites is enough.",
            "Walker Deltas: not begun yet.",
        ],
        ["are enough", "may"],
    ),
    "a number that can improve": (
        [kind_result("delta", 41), kind_result("star", 66, STAR, is_finished=True)],
        [
            "52 satellites are enough 4 orbital planes of 13",
            "It is still being searched whether fewer are enough",
            "Walker Deltas: none of those searched with up to 41 satellites is enough.",
        ],
        ["Fewer are not enough"],
    ),
    "the smallest number": (
        [kind_result("delta", 47, DELTA), kind_result("star", 66, STAR, is_finished=True)],
        [
            "45 satellites are enough 9 orbital planes of 5",
            "Fewer are not enough. The search goes on for constellations with fewer orbital planes",
            "Walker Deltas in fewer than 9 orbital planes: none of those searched with up to 47 satellites "
            "is enough so far.",
        ],
        ["whether fewer"],
    ),
}


"""What is known at three moments, what the page of the job says then, and what it must not say."""


def in_folder_of(service: Service, job: str, kinds: list[KindResult]) -> None:
    """Write what a search has found so far into the folder of a job."""
    folder = service.storage.folder_of(job.rpartition("/")[2])
    (folder / "result/heights").mkdir(parents=True, exist_ok=True)
    request = service.store.get(job.rpartition("/")[2]).request
    (folder / "result/config.toml").write_text(request.configuration, encoding="utf-8")
    write_height(folder / "result", HeightResult(1000.0, tuple(kinds), False, {}))


@pytest.mark.parametrize("moment", RUNNING)
def test_a_running_search_says_what_is_proven_so_far_and_no_more(idle: TestClient, moment: str) -> None:
    kinds, said, not_said = RUNNING[moment]
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    in_folder_of(service, job, kinds)
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert all(part in text for part in said), text
    assert not any(part in text for part in not_said), text
    check_words_of_the_field(page)


@pytest.mark.parametrize("state", ["done", "failed"])
def test_a_search_that_was_stopped_shows_what_is_proven_and_what_to_change(
    idle: TestClient, state: str
) -> None:
    """The search ends by itself when its time is over. A job can also be stopped from outside."""
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    in_folder_of(service, job, RUNNING["a number that can improve"][0])
    service.store.finish(job.rpartition("/")[2], state, "Stopped, because it needed more memory.")
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert "52 satellites" in text
    assert "Walker Deltas: none of those searched with up to 41 satellites is enough." in text
    assert re.search("it is open whether fewer are|It is open whether fewer are enough", text)
    assert "Why not fewer?" not in text  # it is not known that fewer are not enough
    assert "Change" in text
    check_words_of_the_field(page)

    in_folder_of(service, job, [kind_result("delta", 41), kind_result("star", 51)])
    text = text_of(said_to_everybody(idle.get(job).text))
    assert "Walker Stars: none of those searched with up to 51 satellites is enough." in text
    assert "No answer in" in text or "This did not work" in text


@pytest.mark.parametrize("is_finished", [True, False])
def test_smaller_ones_that_are_too_close_to_call_are_said_in_a_plain_line(
    idle: TestClient, is_finished: bool
) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    undecided = dataclasses.replace(
        kind_result("delta", 90, DELTA, is_finished=is_finished),
        undecided_layouts=(UndecidedLayout(22, 2, 7),),
    )
    in_folder_of(service, job, [undecided, kind_result("star", 90, STAR, is_finished=True)])
    text = text_of(said_to_everybody(idle.get(job).text))
    if not is_finished:
        assert "Whether fewer are enough is too close to call." in text and "Fewer are not enough" not in text
    service.store.finish(job.rpartition("/")[2], "done")
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert (
        "45 satellites are enough. Whether fewer are could not be decided for 1 smaller constellation, too "
        "close to call. All others of those searched with fewer satellites are not enough." in text
    )
    assert "Why not fewer?" not in text and "You have found 45 satellites" in text
    assert "not every one to be the fewest satellites" in text
    assert ("The search ended after" in text) == (not is_finished)
    assert idle.get(f"/api{job}").json()["answer_is"] == "enough, fewer undecided"
    check_words_of_the_field(page)

    nothing = dataclasses.replace(undecided, designs=(), is_finished=True)
    in_folder_of(service, job, [nothing])
    text = text_of(said_to_everybody(idle.get(job).text))
    assert "No constellation was found that is enough Nearly every constellation of those searched" in text


def test_the_table_says_what_is_proven_of_its_lines(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    in_folder_of(
        service,
        job,
        [
            kind_result("delta", 90, DELTA, is_finished=True),
            kind_result("star", 90, STAR, is_finished=True),
        ],
    )
    service.store.finish(job.rpartition("/")[2], "done")
    text = text_of(said_to_everybody(idle.get(job).text))
    assert (
        "Each line is proven to be the fewest satellites, of those searched, for its number of orbital "
        "planes." in text
    )
    assert (
        "none of those searched with up to 90 satellites is enough. Larger ones were not all searched."
        in text
    )
    assert "Every constellation of those searched, with fewer than 45 satellites, has a coverage gap." in text
    in_folder_of(service, job, RUNNING["the smallest number"][0])
    text = text_of(said_to_everybody(idle.get(job).text))
    assert "Each line is proven to be enough, but not every one to be the fewest satellites." in text


def test_a_large_search_gets_a_limit_of_planes_and_says_so_before_and_after(tmp_path: Path) -> None:
    settings = dataclasses.replace(SETTINGS, max_minutes=1)
    visitor = TestClient(create_app(tmp_path, settings))
    large = {"use": "answers", "places": "The whole Earth", "view": "blocked", "height": "higher"}
    before = visitor.post("/two-views", data=large).json()
    assert "this website will look at up to 25 orbital planes only" in text_of(before["limit"])
    assert before["answers"]["planes"] == "any" and "max_num_planes" not in before["text"]

    job = visitor.post("/searches", data=large).url.path
    known = visitor.get(f"/api{job}").json()
    assert known["has_plane_limit_of_site"] and "max_num_planes = 25" in known["configuration"]
    service = visitor.app.state.service
    service.store.take_next()
    in_folder_of(service, job, [kind_result("delta", 90, DELTA, is_finished=True)])
    service.store.finish(job.rpartition("/")[2], "done")
    text = text_of(visitor.get(job).text)
    assert "This website looked at up to 25 orbital planes only" in text and "You allowed" not in text
    again = visitor.get(f"/?job={job.rpartition('/')[2]}").text
    assert re.search(r'name="planes" value="any" checked', again)

    small = visitor.post("/two-views", data={"places": "Denmark"}).json()
    assert small["limit"] == ""


def test_a_design_that_is_too_large_to_simulate_again_has_a_page(tmp_path: Path) -> None:
    visitor = TestClient(create_app(tmp_path, dataclasses.replace(SETTINGS, max_simulation_work=1000)))
    job = visitor.post("/searches", data={"use": "answers"}).url.path
    service = visitor.app.state.service
    service.store.take_next()
    in_folder_of(service, job, RUNNING["the smallest number"][0])
    result = service.storage.folder_of(job.rpartition("/")[2]) / "result"
    write_designs(read_search(result))
    (result.parent / "printed-2.txt").touch()
    service.store.finish(job.rpartition("/")[2], "done")
    assert "45 satellites" in text_of(visitor.get(job).text)
    refused = visitor.post(f"{job}/figures")
    assert refused.status_code == 422 and "This server takes at most" in text_of(refused.text)


def test_a_result_of_an_older_version_is_not_shown_but_its_files_are(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "text", "text": SMALL_SEARCH}).url.path
    service = idle.app.state.service
    with sqlite3.connect(service.store.path) as database:
        ((stored,),) = database.execute("SELECT request FROM jobs")
        older = json.loads(stored) | {"second_configuration": SMALL_SEARCH}
        database.execute("UPDATE jobs SET request = ?, state = 'done'", [json.dumps(older)])
    folder = service.storage.folder_of(job.rpartition("/")[2])
    (folder / "second").mkdir(parents=True)
    (folder / "second/designs.csv").touch()
    page = text_of(idle.get(job).text)
    assert "It was made by an older version of this website" in page and "second/designs.csv" in page
    assert idle.get(f"/api{job}").json()["designs"] == []
    assert idle.get("/queue").status_code == 200


def test_a_limit_that_a_visitor_set_is_named_and_one_click_takes_it_away(anna: TestClient) -> None:
    first = run(anna, "/searches", QUICK | {"planes": "three"})
    page = text_of(anna.get(first).text)
    assert "You allowed up to 3 orbital planes. With more, fewer satellites may be enough." in page
    assert re.search(
        r"of those searched, with fewer than \d+ satellites and at most 3 orbital planes, has a coverage gap",
        page,
    )
    assert "up to 3 planes" in page and "Search again with any number of planes" in page
    wider = run(anna, f"{first}/more-planes", {})
    assert "You allowed" not in text_of(anna.get(wider).text)
    assert anna.post(f"{wider}/more-planes").status_code == 422


def test_the_part_for_engineers_says_where_to_get_the_program(tmp_path: Path) -> None:
    def shown(name: str, **addresses: str) -> str:
        visitor = TestClient(create_app(tmp_path / name, ServerSettings(**addresses)))
        job = visitor.post("/searches", data={"use": "answers"}).url.path
        service = visitor.app.state.service
        service.store.take_next()
        in_folder_of(service, job, [kind_result("delta", 41)])
        service.store.finish(job.rpartition("/")[2], "done")
        return visitor.get(job).text

    page = shown("default")
    address = ServerSettings().repository_address
    assert f"git clone {address}.git" in (REPOSITORY / "README.md").read_text(encoding="utf-8")
    assert f'<a href="{address}">' in page and "how to install it" in page
    assert "“Optimal Regional LEO Walker NTN Constellation Synthesis”" in page
    page = shown("own", repository_address="", paper_address="https://example.org/paper?a=1&b=2")
    assert "Ask the owner of this website where to get it." in page and address not in page
    assert '<a href="https://example.org/paper?a=1&amp;b=2">Optimal Regional LEO' in page
