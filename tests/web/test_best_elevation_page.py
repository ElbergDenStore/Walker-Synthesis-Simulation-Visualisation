"""The second question, "How good can N satellites be?": one form for both, its result, and the way from one
question to the other."""

import dataclasses
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.test_pages import (
    SETTINGS,
    anna,
    check_words_of_the_field,
    data,
    idle,
    run,
    said_to_everybody,
    text_of,
)
from walkersim.config import BestElevationConfig, SmallestSearchConfig, load_config
from walkersim.synthesis.best_elevation.report import BETWEEN_IS_OPEN
from walkersim.synthesis.best_elevation.result_files import write_height
from walkersim.synthesis.best_elevation.search import (
    ElevationAnswer,
    HIGHEST_deg,
    PlaneLimit,
    RatedDesign,
)
from walkersim.synthesis.best_elevation.search_result import HeightResult, KindResult, not_searched_yet
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.web.app import create_app
from walkersim.web.configuration_text import configuration_of
from walkersim.web.elevation_words import fewer_planes, nothing_reaches, too_few, with_all
from walkersim.web.other_question import higher_elevation, more_satellites
from walkersim.web.plane_limit import LIMIT_OF_SITE

__all__ = ["anna", "data", "idle"]
"""The fixtures of test_pages.py: a server that works, and one that does not."""

ASKED = {"use": "answers", "question": "elevation", "places": "Denmark"}
QUESTION = BestElevationConfig(
    kind="both", orbit_heights_km=(1000.0,), latitude_range_deg=(59.8, 83.6), num_sats=60
)
DELTA = FoundDesign(1000.0, "delta", 60, 10, 6, 6, 75.97, None, 0.001)
STAR = FoundDesign(1000.0, "star", 60, 4, 15, 2.0, 90.0, 45.0, 0.001)
FEWER = FoundDesign(1000.0, "star", 57, 3, 19, 1.5, 90.0, 60.0, 0.001)


def kind_result(kind: str, planes_settled: int | None, *designs: tuple[float, FoundDesign]) -> KindResult:
    """Return what a search knows of one kind, whose designs guarantee these elevations."""
    limits = [PlaneLimit(0, 0.0)]
    limits += [PlaneLimit(design.num_planes, round(deg + 0.01, 2)) for deg, design in designs]
    rated = tuple(RatedDesign(deg, design) for deg, design in designs)
    return KindResult(kind, ElevationAnswer(rated, tuple(limits), planes_settled), 9, 1.0)


def height_result(*kinds: KindResult, is_finished: bool = True) -> HeightResult:
    height = HeightResult(1000.0, kinds, None, HIGHEST_deg, 0.0, {}, is_finished)
    if not is_finished or height.best is None:
        return height
    none_reaches_deg = height.none_reaches_deg()
    return dataclasses.replace(height, uses_all=height.best, none_that_uses_all_reaches_deg=none_reaches_deg)


@pytest.fixture(scope="module")
def result(anna: TestClient) -> str:
    """The address of a finished search with a few satellites."""
    return run(anna, "/searches", ASKED | {"num_sats": "26"})


def test_the_first_page_asks_either_question_and_shows_which(idle: TestClient) -> None:
    for address, asked in (("/", "satellites"), ("/?question=elevation", "elevation")):
        page = idle.get(address).text
        assert re.findall(r'name="question" value="(\w+)" checked', page) == [asked]
        check_words_of_the_field(page)
    assert "How good can N satellites be for YOUR region?" in page
    assert "num_sats = 60" in page and "min_elevation_deg =" not in page  # the text under "Advanced"
    for link in (
        'href="/" data-question="satellites"',
        'href="/?question=elevation" data-question="elevation"',
    ):
        assert link in idle.get("/queue").text


def test_one_form_makes_both_searches_with_the_same_answers(idle: TestClient) -> None:
    both = {"places": ["Denmark", "Norway"], "in_view": "two", "height": "low", "planes": "six"}
    both |= {"arrangement": "delta", "view": "own", "min_elevation_deg": "15", "num_sats": "80"}
    searches = []
    for question in ("satellites", "elevation"):
        made = idle.post("/two-views", data=both | {"question": question}).json()
        searches.append(configuration_of(made["text"]))
        back = idle.post(
            "/two-views", data={"changed": "text", "text": made["text"], "places": both["places"]}
        )
        assert back.json()["answers"] == made["answers"]
    smallest, best = searches
    assert isinstance(smallest, SmallestSearchConfig) and isinstance(best, BestElevationConfig)
    assert (smallest.min_elevation_deg, best.num_sats) == (15, 80)
    assert best.at_elevation(15.0) == smallest


def test_what_belongs_to_the_other_question_is_not_looked_at(idle: TestClient) -> None:
    hidden = {"view": "own", "min_elevation_deg": "95"}
    assert "text" in idle.post("/two-views", data=hidden | {"question": "elevation"}).json()
    assert "text" in idle.post("/two-views", data={"num_sats": "x"}).json()
    for wrong, said in (("x", "must be a number"), ("0", "between 1 and"), ("2.5", "whole number")):
        problem = idle.post("/two-views", data={"question": "elevation", "num_sats": wrong}).json()["problem"]
        assert problem.startswith("The number of satellites") and said in problem


def test_both_sides_of_the_answer_are_said_in_words(anna: TestClient, result: str) -> None:
    page = anna.get(result).text
    known = anna.get(f"/api{result}").json()
    best = max(known["designs"], key=lambda design: design["min_elevation_deg"])
    reached, out_of_reach = f"{best['min_elevation_deg']:.2f}°", f"{best['none_reaches_deg']:.2f}°"
    assert best["none_reaches_deg"] == pytest.approx(best["min_elevation_deg"] + 0.01)
    text = text_of(said_to_everybody(page))
    assert (
        f"With at most 26 satellites, one always stands at least {reached} above the horizon, at every place "
        "from 54.6° north to 57.8° north, day and night." in text
    )
    assert (
        f"No constellation of those searched, with at most 26 satellites, guarantees {out_of_reach}. Both are"
        in text
    )
    assert "Denmark, at most 26 satellites, orbit height 1000 km" in text
    assert f"What does {reached} mean?" in text and "It does not say how fast the internet is" in text
    assert "cannot be shown" not in text and "could not be drawn" not in text
    assert "walkersim synthesize best-elevation configuration.toml --output result" in text_of(page)
    assert re.search(r"Delta \d+/\d+/\d", text_of(page))
    check_words_of_the_field(page)
    assert f"{reached} with {best['num_sats']} satellites" in text_of(anna.get("/queue").text)


def test_the_pictures_are_of_the_guaranteed_elevation(anna: TestClient, result: str, data: Path) -> None:
    folder = data / "jobs" / result.rpartition("/")[2]
    design = load_config(folder / "result/best_design.toml")
    best = max(one["min_elevation_deg"] for one in anna.get(f"/api{result}").json()["designs"])
    assert design.min_elevation_deg == best
    summary = json.loads((folder / "simulation/summary.json").read_text(encoding="utf-8"))["summary"]
    assert summary["worst_coverage_pct"] == 100
    shown = said_to_everybody(anna.get(result).text)
    assert len(re.findall(r'<img src="[^"]+/files/pictures/', shown)) == 2


def test_every_line_of_the_table_can_be_looked_at_and_has_its_elevation(
    anna: TestClient, result: str
) -> None:
    designs = anna.get(f"/api{result}").json()["designs"]
    table = said_to_everybody(anna.get(result).text).partition("<table")[2].partition("</table>")[0]
    assert text_of(table).count("Look at it") == len(designs) - 1 >= 1
    fewest = min(designs, key=lambda design: design["num_planes"])
    form = {"orbit_height_km": str(fewest["orbit_height_km"]), "num_planes": str(fewest["num_planes"])}
    looked_at = text_of(anna.get(run(anna, f"{result}/simulate", form)).text)
    assert (
        f"minimum elevation of {fewest['min_elevation_deg']:g}° or higher for 100 % of the time" in looked_at
    )
    best = anna.post(f"/api{result}/simulations", json={"orbit_height_km": 1000}).json()["configuration"]
    assert configuration_of(best).min_elevation_deg == max(one["min_elevation_deg"] for one in designs)


def test_the_engineers_figures_are_those_of_the_best_design(anna: TestClient, result: str) -> None:
    figures = anna.post(f"/api{result}/figures").json()["configuration"]
    designs = anna.get(f"/api{result}").json()["designs"]
    assert configuration_of(figures).min_elevation_deg == max(one["min_elevation_deg"] for one in designs)
    assert anna.post(f"{result}/nearest-miss").status_code == 422  # it is about the smallest
    assert anna.post(f"{result}/explain", data={"num_planes": "x"}).status_code == 422


def test_from_each_result_the_other_question_is_one_click(anna: TestClient, result: str) -> None:
    asked = {"use": "answers", "places": "Denmark", "view": "open", "arrangement": "star", "planes": "six"}
    first = run(anna, "/searches", asked | {"in_view": "two"})
    page = anna.get(first).text
    answer = r"The smallest Walker Star of those searched, [^.]* has (\d+) satellites for 10°\."
    num_sats = int(re.search(answer, text_of(page))[1])
    suggested = re.search(r'<input name="num_sats"[^>]* value="(\d+)"', page)[1]
    assert int(suggested) == more_satellites(num_sats)
    second = anna.post(f"{first}/best-elevation", data={"num_sats": suggested}).url.path
    best = configuration_of(anna.get(f"/api{second}").json()["configuration"])
    assert best.num_sats == int(suggested)
    smallest = configuration_of(anna.get(f"/api{first}").json()["configuration"])
    assert best.at_elevation(10.0) == smallest  # everything else was carried over
    assert anna.get(f"/api{second}").json()["places"] == ["Denmark"]

    back = re.search(r'<input name="min_elevation_deg"[^>]* value="(\d+)"', anna.get(result).text)[1]
    third = anna.post(f"{result}/smallest", data={"min_elevation_deg": back}).url.path
    described = anna.get(f"/api{third}").json()
    assert configuration_of(described["configuration"]).min_elevation_deg == int(back)
    assert described["places"] == ["Denmark"]
    refused = anna.post(f"{first}/best-elevation", data={"num_sats": "many"})
    assert refused.status_code == 422 and "must be a number" in text_of(refused.text)
    page = anna.get(f"/?job={first.rpartition('/')[2]}&question=elevation").text
    assert re.search(r'name="question" value="elevation" checked', page)
    assert re.search(r'name="planes" value="six" checked', page)


def test_the_limit_of_the_site_is_said_before_and_not_carried_over(tmp_path: Path) -> None:
    visitor = TestClient(create_app(tmp_path, dataclasses.replace(SETTINGS, max_minutes=2)))
    large = {"use": "answers", "question": "elevation", "places": "Greenland", "num_sats": "150"}
    before = visitor.post("/two-views", data=large).json()
    assert f"will look at up to {LIMIT_OF_SITE} orbital planes" in text_of(before["limit"])
    job = visitor.post("/searches", data=large).url.path
    known = visitor.get(f"/api{job}").json()
    assert known["has_plane_limit_of_site"] and "max_num_planes = 25" in known["configuration"]
    smallest = visitor.post(f"/api{job}/smallest", json={"min_elevation_deg": 10}).json()
    assert "max_num_planes" not in smallest["configuration"]
    many = visitor.post("/two-views", data=large | {"height": "compare"}).json()["limit"]
    assert "the answers for the greatest orbit heights, which come first" in text_of(many)
    refused = visitor.post("/two-views", data=large | {"num_sats": "1900"}).json()["problem"]
    most = int(re.search(r"up to about (\d+) satellites are, and not 1,900\.", refused)[1])
    assert "limit" in visitor.post("/two-views", data=large | {"num_sats": str(most)}).json()
    assert "problem" in visitor.post("/two-views", data=large | {"num_sats": str(most + 10)}).json()


def test_too_few_satellites_are_an_answer(anna: TestClient) -> None:
    job = run(anna, "/searches", ASKED | {"places": "Greenland", "num_sats": "5"})
    page = anna.get(job).text
    text = text_of(said_to_everybody(page))
    assert "5 satellites are not enough" in text
    assert (
        "No constellation of those searched, with at most 5 satellites, always keeps a satellite above the "
        "horizon at every place. For that, a constellation of those searched needs at least 9 "
        "satellites." in text
    )
    assert re.search(r'<input name="min_elevation_deg"[^>]* value="10"', page)
    check_words_of_the_field(page)
    assert anna.get("/queue").status_code == 200


def stopped(service: object, job: str, height: HeightResult) -> None:
    """Write what a search has found so far into the folder of a job."""
    folder = service.storage.folder_of(job.rpartition("/")[2])
    (folder / "result/heights").mkdir(parents=True, exist_ok=True)
    request = service.store.get(job.rpartition("/")[2]).request
    (folder / "result/config.toml").write_text(request.configuration, encoding="utf-8")
    write_height(folder / "result", height)


SO_FAR = height_result(
    not_searched_yet("delta", 9), kind_result("star", None, (22.54, STAR)), is_finished=False
)
FURTHER = height_result(
    kind_result("delta", 14, (24.99, DELTA)), kind_result("star", None, (22.54, STAR)), is_finished=False
)


def test_a_running_search_says_what_is_proven_and_that_more_may_come(idle: TestClient) -> None:
    job = idle.post("/searches", data=ASKED | {"places": "Greenland"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    stopped(service, job, SO_FAR)
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert "At least 22.54° A satellite can always stand that high: 4 orbital planes of 15" in text
    assert "proven, but a higher answer may still come" in text
    assert "Walker Deltas: not begun yet. No Walker Star of those searched guarantees 22.55°." in text
    assert "90.00" not in text and "data-number=" in page
    check_words_of_the_field(page)
    stopped(service, job, FURTHER)
    text = text_of(said_to_everybody(idle.get(job).text))
    assert (
        "No Walker Delta of those searched with up to 14 orbital planes guarantees 25.00°. More are being "
        "searched." in text
    )


@pytest.mark.parametrize("state", ["done", "failed"])
def test_a_stopped_search_shows_what_is_proven(idle: TestClient, state: str) -> None:
    """The search ends by itself when its time is over. A job can also be stopped, or end with an error."""
    job = idle.post("/searches", data=ASKED | {"places": "Greenland"}).url.path
    service = idle.app.state.service
    service.store.take_next()
    stopped(service, job, FURTHER)
    service.store.finish(job.rpartition("/")[2], state, "Something went wrong on this server.")
    page = idle.get(job).text
    text = text_of(said_to_everybody(page))
    assert "24.99°" in text and "90.00" not in text
    assert (
        "No Walker Delta of those searched with up to 14 orbital planes guarantees 25.00°. More were not "
        "searched to the" in text
    )
    assert "No constellation of those searched" not in text
    assert ("This did not work Something went wrong" in text) == (state == "failed")
    check_words_of_the_field(page)
    nothing = height_result(kind_result("delta", 3), not_searched_yet("star", 9), is_finished=False)
    stopped(service, job, nothing)
    text = text_of(said_to_everybody(idle.get(job).text))
    assert "No Walker Delta of those searched with up to 3 orbital planes is enough." in text
    assert "Walker Stars: not" in text
    assert "not enough" not in text  # which is not known


def test_what_could_not_be_decided_and_what_exactly_so_many_do_is_said() -> None:
    best = (22.5, FEWER)
    height = height_result(kind_result("delta", None), kind_result("star", None, best))
    assert nothing_reaches(height, QUESTION).endswith("guarantees 22.51°.")
    exactly = dataclasses.replace(
        height, uses_all=RatedDesign(20.4, STAR), none_that_uses_all_reaches_deg=20.41
    )
    said = with_all(exactly, QUESTION)
    assert said == (
        "The best one needs only 57 of your 60 satellites. With exactly 60 satellites, the best of those "
        "searched guarantees 20.40°, which is less, in 4 orbital planes of 15. No constellation of those "
        "searched, with exactly 60 satellites, guarantees 20.41°."
    )

    star = height.kinds[1]
    doubtful = dataclasses.replace(
        star, answer=dataclasses.replace(star.answer, limits=(PlaneLimit(0, 0.0), PlaneLimit(3, 22.54)))
    )
    height = height_result(kind_result("delta", None), doubtful)
    limited = dataclasses.replace(QUESTION, max_num_planes=6)
    assert nothing_reaches(height, limited) == (
        "No constellation of those searched, with at most 60 satellites and at most 6 orbital planes, "
        f"guarantees 22.54°. {BETWEEN_IS_OPEN}"
    )
    assert fewer_planes(height, QUESTION) == [
        "With 2 orbital planes or fewer, none of those searched always keeps a satellite above the horizon."
    ]
    never = dataclasses.replace(kind_result("delta", None), fewest_at_horizon=None)
    assert "No number of satellites is enough" in too_few(height_result(never), QUESTION)


def test_the_suggested_numbers_are_round_and_larger() -> None:
    assert [more_satellites(number) for number in (1, 13, 45, 112, 314)] == [10, 20, 60, 150, 450]
    assert [higher_elevation(deg) for deg in (0.08, 20.39, 24.99, 79.5)] == [5, 25, 30, 85]
