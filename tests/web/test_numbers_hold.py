"""What a page prints of a proof holds as printed (D55): read back, no number says more than is stored."""

import dataclasses
import re

import pytest
from fastapi.testclient import TestClient

from tests.web.test_best_elevation_page import height_result, kind_result, stopped
from tests.web.test_pages import anna, data, grid, idle, search
from tests.web.test_search_page import in_folder_of
from tests.web.test_search_page import kind_result as smallest_result
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.web.wording import share_in_words

__all__ = ["anna", "data", "grid", "idle", "search"]
"""The fixtures of test_pages.py."""

TWO_PLANES = FoundDesign(1000.0, "delta", 68, 2, 34, 0, 74.7015, None, 0.0003718492096208224)
SEVEN_PLANES = FoundDesign(1000.0, "delta", 49, 7, 7, 2, 75.35192, None, 0.7296261355613601)
STAR = FoundDesign(1000.0, "star", 52, 4, 13, 2.0, 90.0, 46.49123, 0.190999)


def engineers_table(page: str) -> list[dict[str, str]]:
    """Return the lines of the table of designs, by the names of its columns."""
    table = page.partition("<h3>Designs</h3>")[2].partition("</table>")[0]
    names = re.findall(r"<th>(.*?)</th>", table)
    lines = re.findall(r"<tr>\s*(<td>.*?)</tr>", table, flags=re.DOTALL)
    return [dict(zip(names, re.findall(r"<td>(.*?)</td>", line), strict=True)) for line in lines]


def finished_job(idle: TestClient, form: dict[str, str]) -> str:
    """Queue a search and say that it is over. Its files come later."""
    job = idle.post("/searches", data={"use": "answers"} | form).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    return job


def spacing_in(text: str) -> float:
    """Return the angle between planes from the page: "46.49°", or exactly "360°/7"."""
    angle, _, num_planes = text.replace("°", "").partition("/")
    return float(angle) / float(num_planes or 1)


def test_a_margin_is_rounded_down_as_the_command_does_and_angles_are_not_rounded(idle: TestClient) -> None:
    """The page said 0.0004 of a proven 0.000372, and 51.43° of planes that are 360°/7 apart."""
    job = finished_job(idle, {})
    kinds = [smallest_result("delta", 90, SEVEN_PLANES, TWO_PLANES, is_finished=True)]
    in_folder_of(idle.app.state.service, job, [*kinds, smallest_result("star", 90, STAR, is_finished=True)])
    lines = engineers_table(idle.get(job).text)
    by_notation = {line["Walker"].split()[1]: line for line in lines}
    assert by_notation["68/2/0"]["Margin"] == "0.0003°" and by_notation["49/7/2"]["Margin"] == "0.7296°"
    for design in (TWO_PLANES, SEVEN_PLANES):
        line = by_notation[design.walker_notation]
        assert line["Margin"] == f"{margin_text(design.margin_deg)}°"
        assert float(line["Margin"][:-1]) <= design.margin_deg
        assert float(line["Inclination"][:-1]) == design.inclination_deg
        assert spacing_in(line["Planes apart"]) == pytest.approx(360 / design.num_planes, rel=1e-15)


def test_the_distance_between_the_planes_of_a_star_is_the_stored_one(idle: TestClient) -> None:
    job = finished_job(idle, {"arrangement": "star"})
    one_plane = dataclasses.replace(STAR, num_sats=70, num_planes=1, sats_per_plane=70, phasing=0.5)
    stars = smallest_result("star", 90, STAR, one_plane, is_finished=True)
    in_folder_of(idle.app.state.service, job, [stars])
    assert [line["Planes apart"] for line in engineers_table(idle.get(job).text)] == ["46.49123°", "–"]


def test_the_numbers_of_an_elevation_are_the_stored_ones(idle: TestClient) -> None:
    job = finished_job(idle, {"question": "elevation", "arrangement": "delta"})
    stopped(idle.app.state.service, job, height_result(kind_result("delta", None, (20.43, SEVEN_PLANES))))
    (line,) = engineers_table(idle.get(job).text)
    assert line["Guaranteed"] == "20.43°" and line["Inclination"] == "75.35192°"
    assert line["Planes apart"] == "360°/7"


def test_no_margin_of_a_real_search_is_more_than_was_proven(anna: TestClient, search: str, grid: str) -> None:
    for job in (search, grid):
        stored = {
            (design["orbit_height_km"], design["num_sats"], design["num_planes"]): design["margin_deg"]
            for design in anna.get(f"/api{job}").json()["designs"]
        }
        lines = engineers_table(anna.get(job).text)
        assert len(lines) == len(stored)
        for line in lines:
            num_sats, num_planes, _ = line["Walker"].split()[1].split("/")
            margin_deg = stored[float(line["Height"].removesuffix(" km")), int(num_sats), int(num_planes)]
            assert 0 <= margin_deg - float(line["Margin"][:-1]) < 1e-4


def test_a_share_of_the_time_is_100_only_if_nothing_is_missing() -> None:
    assert [share_in_words(share) for share in (100, 99.99999, 99.93, 0)] == ["100", "99.9999", "99.93", "0"]
