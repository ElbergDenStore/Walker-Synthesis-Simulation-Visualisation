"""Every page, asked for without a browser, around one real search with its real commands."""

import html
import io
import json
import re
import shutil
import sys
import tomllib
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import get_args

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import SMALL_SEARCH, wait_until
from walkersim.config import SmallestSearchConfig, load_config, preset_path
from walkersim.config.result_folder import SMALLEST_SEARCH, content_of
from walkersim.web import job_folder, results
from walkersim.web.app import create_app
from walkersim.web.choices import EXAMPLES
from walkersim.web.job_commands import COMMANDS_OF_KIND
from walkersim.web.job_types import JobKind
from walkersim.web.limits import check_configuration
from walkersim.web.places import COMMON_PLACES, all_places
from walkersim.web.results import RESULTS
from walkersim.web.settings import ServerSettings, load_settings
from walkersim.web.term_links import ANCHORS

REPOSITORY = Path(__file__).parents[2]


SETTINGS = ServerSettings(threads_per_job=2)


QUICK = {
    "use": "answers",
    "places": "Denmark",
    "view": "open",
    "height": "own",
    "lowest_km": "1000",
    "highest_km": "1200",
    "num_heights": "2",
}


"""Answers of the first page that make a search of a second, at two orbit heights."""


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("website")


@pytest.fixture(scope="module")
def anna(data: Path) -> Iterator[TestClient]:
    """The first visitor of a server that works."""
    with TestClient(create_app(data, SETTINGS)) as client:
        yield client


@pytest.fixture
def bo(anna: TestClient) -> TestClient:
    """Another visitor of the same server."""
    return TestClient(anna.app)


@pytest.fixture
def idle(tmp_path: Path) -> TestClient:
    """A visitor of a server whose workers have not started, so that every job stays in the queue."""
    return TestClient(create_app(tmp_path, SETTINGS))


@pytest.fixture(scope="module")
def search(anna: TestClient) -> str:
    """The address of a finished search, asked for with the questions."""
    return run(anna, "/searches", QUICK)


@pytest.fixture(scope="module")
def grid(anna: TestClient) -> str:
    """The address of a finished grid search, asked for with a text."""
    return run(anna, "/searches", {"use": "text", "text": SMALL_SEARCH})


def folder_of(client: TestClient, job: str) -> Path:
    """Return the folder of a job, given its address."""
    return client.app.state.service.storage.folder_of(job.rpartition("/")[2])


def designs_of(client: TestClient, job: str, orbit_height_km: float) -> list[dict]:
    """Return the constellations that a search has found at an orbit height, as a script reads them."""
    designs = client.get(f"/api{job}").json()["designs"]
    return [design for design in designs if design["orbit_height_km"] == orbit_height_km]


def run(client: TestClient, address: str, form: dict[str, str | list[str]]) -> str:
    """Send a form, wait for its job, and return the address of the job."""
    page = client.post(address, data=form)
    assert page.status_code == 200, page.text
    job = page.url.path
    wait_until(lambda: client.get(f"/api{job}").json()["state"] not in ("queued", "running"), 60)
    state = client.get(f"/api{job}").json()
    assert state["state"] == "done", state["message"]
    return job


def text_of(page: str) -> str:
    """Return the words on a page. A link to "Orbital mechanics 101" is a word like others."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</?a\b[^>]*>", "", page))).split())


def said_to_everybody(page: str) -> str:
    """Return the part of a page that every visitor reads, without "Orbital mechanics 101"."""
    page = page.partition("<main")[2].partition("</main>")[0]
    return re.split(r'<details class="(?:engineers|advanced)"', page)[0]


def check_words_of_the_field(page: str) -> None:
    """Every word of the field on a page has an entry in "Orbital mechanics 101" and leads to it, and the
    words of our own that stood for them once do not come back."""
    shown = said_to_everybody(page)
    text = text_of(shown)
    assert not RETIRED.search(text), RETIRED.findall(text)
    # A word that is only in a heading or a button need not lead anywhere.
    unlinked = re.sub(
        r"<(h1|h2|legend|button|summary|label|svg|select|th)\b.*?</\1>", " ", shown, flags=re.DOTALL
    )
    unlinked = re.sub(r'<[^>]*class="over".*?</p>|<a (?!class="term").*?</a>', " ", unlinked, flags=re.DOTALL)
    leads_to = set(re.findall(r'<a class="term" href="#([^"]+)"', shown))
    for word in WORDS_OF_THE_FIELD.findall(text):
        assert word.lower().removesuffix("s") in ANCHORS, f"{word} has no entry"
    for word in WORDS_OF_THE_FIELD.findall(text_of(unlinked)):
        assert ANCHORS[word.lower().removesuffix("s")] in leads_to, f"{word} leads nowhere"
    for anchor in leads_to:
        assert f'<section id="{anchor}">' in page


RETIRED = re.compile(r"\brings?\b|tilt|criss|side-by-side|\bstrips?\b|\breach(?:es)?\b", re.IGNORECASE)


WORDS_OF_THE_FIELD = re.compile(
    r"\b(?:orbit heights?|orbital planes?|orbits?|planes?|inclinations?|minimum elevations?|elevations?"
    r"|footprints?|in view|coverage gaps?|zonal coverage|coverage|constellations?|shells?|Walker \w+"
    r"|phasings?|latitude bands?|mirror bands?|bands?|latitudes?|ground tracks?|proven|altitudes?"
    r"|apogees?|perigees?|eccentricity|ascending nodes?|RAAN|azimuth|nadir|zenith|slant range|beams?"
    r"|throughput|SINR|PFD"
    r"|geostationary|TOML|UTC|UEs?|margins?|seams?)\b",
    re.IGNORECASE,
)


def test_the_first_page_speaks_the_words_of_the_field(idle: TestClient) -> None:
    page = idle.get("/")
    assert page.status_code == 200
    assert "<h1>How many satellites does it take to service YOUR region?</h1>" in page.text
    check_words_of_the_field(page.text)
    assert "Greenland" in page.text


def test_every_page_has_orbital_mechanics_101_closed_and_the_name_of_the_site(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    for address in ("/", job, "/queue", "/settings", "/scripts", "/nowhere"):
        page = idle.get(address).text
        assert '<details class="mechanics" id="orbital-mechanics-101">' in page
        assert re.search(r"<title>[^<]+ · Optimal Walker Constellation Synthesis</title>", page), address
        assert '<a class="name" href="/">Optimal Walker Constellation Synthesis</a>' in page
        for place in ("earth-turns", "planes-drift", "north-lower", "apogee-stays"):  # of the moving pictures
            assert page.count(f'id="{place}"') == 1


def test_the_kind_of_constellation_is_a_question_of_the_first_page(idle: TestClient) -> None:
    before_more = idle.get("/").text.partition('<details class="more"')[0]
    assert re.findall(r'name="arrangement" value="(\w+)" (checked)?', before_more) == [
        ("both", "checked"),
        ("delta", ""),
        ("star", ""),
    ]


def test_a_page_without_scripts_lists_the_common_places_first(idle: TestClient) -> None:
    page = idle.get("/").text
    first, second = re.findall(r'<optgroup label="([^"]+)">(.*?)</optgroup>', page, re.DOTALL)[:2]
    assert first[0] == "Common choices" and first[1].count("<option") == len(COMMON_PLACES) <= 8
    assert "data-common" not in second[1]
    assert page.count("<option") == len(all_places())


def test_one_click_queues_the_example(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "places": "Greenland"})
    assert page.url.path.startswith("/jobs/")
    assert "You are next" in text_of(page.text)
    assert "Greenland, minimum elevation 20°, orbit height 1000 km" in text_of(page.text)


def test_the_result_is_said_in_words_and_in_numbers(anna: TestClient, search: str) -> None:
    page = text_of(anna.get(search).text)
    assert re.search(
        r"\d+ satellites \d+ orbital planes of \d+ satellites?, inclination [\d.]+°, orbit height 1200 km\.",
        page,
    )
    assert (
        "has an elevation of 10° or more, at every place from 54.6° north to 57.8° north. This is proven"
        in page
    )
    assert re.search(r"of those searched, with fewer than \d+ satellites, has a coverage gap\.", page)
    assert "walkersim synthesize numerical configuration.toml --output result" in page
    assert re.search(r"Delta \d+/\d+/\d", page)
    assert "you allowed" not in page and "This website looked at up to" not in page  # nobody set a limit


def test_a_grid_search_says_that_it_is_one(anna: TestClient, grid: str) -> None:
    page = text_of(anna.get(grid).text)
    assert "This is the answer of a grid search: only the constellations of its text were tried" in page
    assert "with up to 4 orbital planes, with up to 12 satellites in each" in page
    assert "walkersim synthesize grid configuration.toml --output result" in page
    assert "grid search from a text" in page


def test_both_arrangements_are_searched_and_the_smaller_is_the_answer(anna: TestClient, search: str) -> None:
    page = text_of(anna.get(search).text)
    smallest = int(re.search(r"(\d+) satellites", page)[1])
    said = re.search(
        r"This is a Walker (?:Delta|Star)\. The smallest Walker (?:Delta|Star) of those searched has (\d+)",
        page,
    )
    assert said and smallest < int(said[1])
    assert min(design["num_sats"] for design in anna.get(f"/api{search}").json()["designs"]) == smallest
    changed = anna.get(f"/?job={search.rpartition('/')[2]}").text
    assert re.search(r'name="arrangement" value="both" checked', changed)


def test_every_word_of_the_field_leads_to_its_entry(anna: TestClient, grid: str, search: str) -> None:
    miss = run(anna, f"{search}/nearest-miss", {})
    simulation = run(anna, f"{search}/simulate", {"orbit_height_km": "1000"})
    for address in (grid, search, miss, simulation, "/queue"):
        check_words_of_the_field(anna.get(address).text)
    for address in (search, miss):
        shown = anna.get(address).text.split('<details class="engineers"')[0]
        pictures = re.findall(r'<img src="([^"]+)"', shown)
        assert pictures and all("/files/pictures/" in picture for picture in pictures)
        for picture in pictures:
            command = anna.get(picture.replace(".png", ".json")).json()["command"]
            assert "--plain" in command


def test_the_nearest_miss_has_fewer_satellites_and_says_how_bad_it_is(anna: TestClient, search: str) -> None:
    smallest = min(design["num_sats"] for design in anna.get(f"/api{search}").json()["designs"])
    miss = anna.get(run(anna, f"{search}/nearest-miss", {})).text
    assert f'<a href="{search}">Back to the result that this belongs to</a>' in miss
    page = text_of(miss)
    assert int(re.search(r"(\d+) are not enough", page)[1]) < smallest
    assert re.search(
        r"The highest one is at an elevation of only [\d.]+°, and the minimum elevation is 10°", page
    )


def test_the_answer_is_shown_while_the_pictures_are_drawn(
    tmp_path: Path, anna: TestClient, search: str
) -> None:
    """The files of a finished job, without its pictures, as a job that still runs."""
    client = TestClient(create_app(tmp_path, SETTINGS))
    finished, service = anna.app.state.service, client.app.state.service
    name = search.rpartition("/")[2]
    job = service.store.ask(finished.store.get(name).request, "somebody")
    service.store.take_next()
    shutil.copytree(
        finished.storage.folder_of(name),
        service.folder_of(job),
        ignore=shutil.ignore_patterns("pictures", "simulation"),
    )
    (service.folder_of(job) / "printed-2.txt").touch()
    page = client.get(f"/jobs/{job.id}").text
    assert "The smallest Walker" in text_of(page) and "Being drawn" in page and "data-live" in page
    service.store.finish(job.id, "done")
    page = client.get(f"/jobs/{job.id}").text
    assert "Being drawn" not in page and "data-live" not in page and "could not be drawn" in page


def test_a_running_grid_search_says_which_sizes_were_not_enough(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "text", "text": SMALL_SEARCH}).url.path
    service = idle.app.state.service
    service.store.take_next()
    folder = service.storage.folder_of(job.rpartition("/")[2])
    folder.mkdir()
    line = "{} satellites: 90 candidates, no gap found in {}; rejected 90\n"
    (folder / "errors.txt").write_text(line.format(43, 0) + line.format(44, 0) + line.format(45, 2))
    assert "up to 44 satellites were not enough" in text_of(idle.get(job).text)


def test_every_picture_and_file_on_the_page_can_be_opened(anna: TestClient, search: str) -> None:
    addresses = set(re.findall(rf'(?:src|href)="({search}/files/[^"]+)"', anna.get(search).text))
    assert {address.rpartition("/")[2] for address in addresses} >= {
        "Smallest_Constellations.png",
        "designs.csv",
        "everything.zip",
    }
    for address in addresses:
        answer = anna.get(address)
        assert answer.status_code == 200
        is_picture = address.endswith(".png")
        assert ("attachment" in answer.headers.get("content-disposition", "")) != is_picture


def test_the_download_opens_with_the_command_line(anna: TestClient, search: str, tmp_path: Path) -> None:
    packed = zipfile.ZipFile(io.BytesIO(anna.get(f"{search}/files/everything.zip").content))
    packed.extractall(tmp_path)
    config = load_config(tmp_path / "walkersim/configuration.toml")  # as the commands on the page name it
    assert config.latitude_range_deg == (54.6, 57.8)
    folder = tmp_path / "walkersim/result"
    assert content_of(folder) == SMALLEST_SEARCH
    assert isinstance(load_config(folder / "config.toml"), SmallestSearchConfig)


def test_another_design_is_simulated_and_a_smaller_one_explained(anna: TestClient, search: str) -> None:
    simulation = run(anna, f"{search}/simulate", {"orbit_height_km": "1000"})
    assert re.search(r"\d+ satellites in \d+ orbital plane", text_of(anna.get(simulation).text))
    assert "Map_Mean_Sats.png" in anna.get(simulation).text

    small = {"num_planes": "2", "sats_per_plane": "8", "inclination_deg": "65", "phasing": "0"}
    explanation = run(anna, f"{search}/explain", {"orbit_height_km": "1000"} | small)
    page = text_of(anna.get(explanation).text)
    assert "are not enough" in page and "The worst gap is at latitude" in page


@pytest.mark.parametrize("kind", ["search", "simulation"])
def test_the_figures_for_engineers_are_drawn_when_somebody_asks(
    anna: TestClient, search: str, kind: str
) -> None:
    shown = search if kind == "search" else run(anna, f"{search}/simulate", {"orbit_height_km": "1200"})
    names = [name.rpartition("/")[2] for name in anna.get(f"/api{shown}").json()["files"]]
    assert "Map_Mean_Sats.png" in names and "Elevation_distribution.png" not in names
    page = anna.get(shown).text
    assert "Draw the engineers’ figures" in page and "walkersim figure run engineers" in page

    asked = anna.post(f"{shown}/figures")
    assert asked.url.path == shown  # they appear where they were asked for
    assert re.search(r'<details class="engineers" id="engineers" open>', asked.text)
    assert "data-live" in asked.text and "Draw the engineers’ figures" not in asked.text
    figures = anna.post(f"/api{shown}/figures").json()["page"]  # the same job
    wait_until(lambda: anna.get(f"/api{figures}").json()["state"] == "done", 60)
    for address in (shown, figures):
        page = anna.get(address).text
        pictures = re.findall(rf'<img src="({figures}/files/engineers/figures/[^"]+)"', page)
        assert len(pictures) == 6
        assert all(anna.get(picture).status_code == 200 for picture in pictures)
        assert "data-live" not in page


def test_a_search_without_an_answer_has_no_figures(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    assert idle.post(f"{job}/figures").status_code == 422


def test_no_page_and_no_file_shows_a_folder_of_the_server(anna: TestClient, search: str, data: Path) -> None:
    secrets = [str(data), str(REPOSITORY), str(Path.home()), sys.prefix]
    own = re.findall(r'href="(/jobs/[^"]+)"', anna.get("/queue").text)
    assert len(own) >= 1
    for job in own:
        shown = [anna.get(job).text, anna.get(f"/api{job}").text]
        for address in anna.get(f"/api{job}").json()["files"]:
            shown.append(anna.get(address).content.decode("latin-1"))
        for secret in secrets:
            assert not any(secret in content for content in shown), (job, secret)


def test_the_same_question_by_someone_else_is_answered_at_once(bo: TestClient, grid: str) -> None:
    page = bo.post("/searches", data={"use": "text", "text": f"# mine\n{SMALL_SEARCH}"})
    assert page.url.path == grid
    assert "Why not fewer?" in page.text


def test_a_search_without_a_result_says_what_to_change(anna: TestClient) -> None:
    text = SMALL_SEARCH.replace("[2, 4]", "[2, 2]").replace("[8, 12]", "[1, 2]")
    page = text_of(anna.get(run(anna, "/searches", {"use": "text", "text": text})).text)
    assert "No answer with up to 2 orbital planes" in page and "if they fly higher" in page
    assert "only went up to 2 orbital planes, with up to 2 satellites in each" in page

    one = {"places": "The whole Earth", "planes": "own", "most_planes": "1", "arrangement": "star"}
    page = text_of(anna.get(run(anna, "/searches", {"use": "answers"} | one)).text)
    assert "No constellation of those searched is enough" in page and "From 1000 km, " in page
    assert "Every Walker Star of those searched, with at most 1 orbital plane, has a coverage gap" in page
    assert "This search went up to 1 orbital plane. More may" in page
    assert "Search again with any number of planes" in page


def test_a_star_of_a_grid_is_explained_as_the_table_prints_it_and_without_a_phasing(idle: TestClient) -> None:
    text = SMALL_SEARCH.replace("delta", "star").replace("first = 60, last = 70, count = 3", FOR_A_STAR)
    grid = idle.post("/searches", data={"use": "text", "text": text}).url.path
    star = {"orbit_height_km": "1000", "num_planes": "3", "sats_per_plane": "8", "inclination_deg": "90"}
    asked = [
        idle.post(f"{grid}/explain", data=star | more).url.path
        for more in ({"kind": "star", "phasing": "1.5"}, {"kind": "star", "phasing": ""}, {"phasing": ""})
    ]
    assert asked[0].startswith("/jobs/") and len(set(asked)) == 1
    for wrong, said in (
        ({"kind": "star", "phasing": "1"}, "1.5"),
        ({"kind": "delta", "phasing": ""}, "0 to 2"),
    ):
        refused = idle.post(f"{grid}/explain", data=star | wrong)
        assert refused.status_code == 422 and said in text_of(refused.text)


FOR_A_STAR = "first = 90, last = 90, count = 1"


def test_only_who_asked_can_cancel_and_strangers_see_no_configuration(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "text", "text": SMALL_SEARCH}).url.path
    stranger = TestClient(idle.app)
    assert "Someone else's: waiting" in text_of(stranger.get("/queue").text)
    assert job not in stranger.get("/queue").text
    assert stranger.post(f"{job}/cancel").status_code == 422
    assert "Cancel</button>" not in stranger.get(job).text
    assert "Cancel</button>" in idle.get(job).text
    assert idle.post(f"{job}/cancel").status_code == 200
    assert idle.get(job).status_code == 404  # it never ran, so nothing is kept


def test_what_a_visitor_types_is_escaped(idle: TestClient) -> None:
    script = "<script>alert(1)</script>"
    page = idle.post(
        "/searches", data={"use": "text", "text": f'"{script}" = 1\n{SMALL_SEARCH}', "places": script}
    )
    assert page.status_code == 422
    assert "unknown key" in page.text and script not in page.text

    simulation = (REPOSITORY / "configs/arctic_ground_stations.toml").read_text(encoding="utf-8")
    page = idle.post("/searches", data={"use": "text", "text": simulation.replace("Svalbard", script)})
    assert page.url.path.startswith("/jobs/")
    assert script not in page.text
    assert script not in idle.get(f"/?job={page.url.path.rpartition('/')[2]}").text


def test_a_file_outside_the_result_cannot_be_named(anna: TestClient, search: str, data: Path) -> None:
    folder = data / "jobs" / search.rpartition("/")[2]
    (folder / "result/link.txt").symlink_to("/etc/passwd")
    (folder / "result/linked").symlink_to("/etc")
    names = "errors.txt printed-1.txt ../../jobs.sqlite %2e%2e/%2e%2e/jobs.sqlite /etc/passwd "
    names += "result/link.txt result/linked/passwd result/../errors.txt result result/%00"
    for name in names.split():
        answer = anna.get(f"{search}/files/{name}")
        assert answer.status_code == 404, name
        assert "root:" not in answer.text
    assert "link" not in str(anna.get(f"/api{search}").json()["files"])


def test_what_does_not_exist_is_a_page_too(idle: TestClient) -> None:
    for address in ("/jobs/none", "/jobs/none/files/x", "/nowhere", "/?job=none", "/jobs/..%2f..%2fetc"):
        answer = idle.get(address)
        assert answer.status_code == 404
        assert "That did not work" in answer.text
    assert idle.get("/api/jobs/none").json() == {
        "error": "There is no such job. Old results are deleted after a while."
    }


def test_a_request_from_another_website_is_refused(idle: TestClient) -> None:
    form = {"use": "text", "text": SMALL_SEARCH}
    for origin in ("https://elsewhere.example", "null"):
        assert idle.post("/searches", data=form, headers={"origin": origin}).status_code == 403
    assert idle.post("/searches", data=form, headers={"origin": "http://testserver"}).status_code == 200


def test_a_request_that_is_too_long_is_refused(idle: TestClient) -> None:
    assert idle.post("/searches", data={"text": "x" * 100_000}).status_code == 413
    assert idle.post("/api/jobs", content=iter([b"x"] * 10)).status_code == 411


def test_browsers_are_told_to_load_nothing_from_elsewhere(idle: TestClient) -> None:
    """The one link that leads away, to a document of this project, loads nothing until somebody follows it."""
    to_document = f'<a href="{ServerSettings().repository_address}/blob/HEAD/docs/real_constellations.md">'
    for address in ("/", "/queue", "/settings", "/scripts", "/static/style.css", "/nowhere"):
        answer = idle.get(address)
        assert "default-src 'none'" in answer.headers["content-security-policy"]
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert not re.search(r'(?:src|href)="(?:https?:)?//', answer.text.replace(to_document, "<a>"))
        assert "set-cookie" not in answer.headers  # only who asks for a job gets one


def test_there_is_no_cookie_until_a_job_is_queued(idle: TestClient) -> None:
    assert "set-cookie" not in idle.post("/two-views", data={"places": "Denmark"}).headers
    assert "set-cookie" not in idle.post("/searches", data={"most_planes": "x", "planes": "own"}).headers
    queued = idle.post("/searches", data={"places": "Denmark"}, follow_redirects=False)
    assert "set-cookie" in queued.headers


def test_the_cookie_is_random_and_a_strange_one_is_replaced(idle: TestClient) -> None:
    answer = idle.post("/searches", data={}, headers={"cookie": "visitor=' OR 1=1"}, follow_redirects=False)
    assert re.search(r"visitor=[\w-]{22}; HttpOnly;.*SameSite=lax", answer.headers["set-cookie"])


def test_the_queue_of_one_visitor_is_limited(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path, ServerSettings(max_waiting_per_visitor=1)))
    assert client.post("/searches", data={"use": "answers", "places": "Denmark"}).status_code == 200
    refused = client.post("/searches", data={"use": "answers", "places": "Norway"})
    assert refused.status_code == 429
    assert "You have 1 jobs waiting" in refused.text


def test_a_full_disk_takes_no_jobs(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path, ServerSettings(min_free_disk_GB=1e9)))
    assert client.post("/searches", data={"use": "answers"}).status_code == 429


def test_the_form_and_the_text_follow_each_other(idle: TestClient) -> None:
    made = idle.post("/two-views", data={"places": "Denmark", "view": "blocked"}).json()
    assert tomllib.loads(made["text"])["min_elevation_deg"] == 30
    back = idle.post("/two-views", data={"changed": "text", "text": made["text"], "places": "Denmark"}).json()
    assert back["answers"] == made["answers"] and back["text"] == made["text"]
    assert (
        "cannot say what this text says"
        in idle.post("/two-views", data={"changed": "text", "text": SMALL_SEARCH}).json()["note"]
    )
    assert (
        "whole number"
        in idle.post("/two-views", data={"planes": "own", "most_planes": "1.5"}).json()["problem"]
    )


def test_every_example_is_a_starting_point_that_a_public_server_takes(idle: TestClient) -> None:
    for name in EXAMPLES:
        page = idle.get(f"/?preset={name}")
        text = html.unescape(re.search(r"<textarea[^>]*>(.*?)</textarea>", page.text, re.DOTALL)[1])
        assert text == preset_path(name).read_text(encoding="utf-8")
        assert check_configuration(text, load_settings(is_public=True)).work > 0
    assert idle.get("/?preset=nothing").status_code == 200


def test_one_arrangement_can_be_asked_for(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "places": "Denmark", "arrangement": "star"})
    assert "Denmark, minimum elevation 20°, orbit height 1000 km, Walker Stars only" in text_of(page.text)


def test_the_queue_says_that_a_search_was_cancelled(idle: TestClient) -> None:
    job = idle.post("/searches", data={"use": "answers"}).url.path
    assert "Your search is cancelled" in text_of(idle.post(f"{job}/cancel").text)


def test_every_kind_of_job_has_commands_a_page_and_a_title() -> None:
    kinds = set(get_args(JobKind))
    assert set(COMMANDS_OF_KIND) == set(RESULTS) - {"grid search"} == kinds
    assert "grid search" in RESULTS
    for page in RESULTS.values():
        assert (REPOSITORY / "src/walkersim/web/templates" / page.template).is_file()


def test_a_refusal_of_the_questions_speaks_of_the_questions(idle: TestClient) -> None:
    fields = [{"planes": "own", "most_planes": "9000"}, {"highest_inclination_deg": "300"}]
    fields += [{"view": "own", "min_elevation_deg": "75", "in_view": "four", "height": "low"}]
    fields += [{"height": "own", "lowest_km": "500", "highest_km": "900", "num_heights": "900"}]
    for entered in fields:
        page = idle.post("/searches", data={"use": "answers"} | entered)
        problem = text_of(re.search(r'<p class="problem" role="alert">(.*?)</p>', page.text)[1])
        assert page.status_code == 422
        assert not re.search(r"\w_\w", problem), problem
        check_words_of_the_field(page.text)


def test_an_impossible_explanation_is_refused(anna: TestClient, search: str) -> None:
    form = {"orbit_height_km": "1000", "num_planes": "3", "sats_per_plane": "9", "inclination_deg": "65"}
    form |= {"kind": "delta", "phasing": "1"}
    for wrong in (
        {"num_planes": "nan"},
        {"num_planes": "9999999"},
        {"orbit_height_km": "1"},
        {"phasing": "--draw"},
    ):
        assert anna.post(f"{search}/explain", data=form | wrong).status_code == 422
    assert anna.post(f"{search}/simulate", data={"orbit_height_km": "../x"}).status_code == 422


def test_a_refused_form_comes_back_as_it_was_sent(idle: TestClient) -> None:
    sent = {
        "places": ["", "Kenya", "Norway"],
        "view": "open",
        "height": "own",
        "lowest_km": "700",
        "highest_km": "",
    }
    page = idle.post(
        "/searches",
        data=sent | {"use": "answers", "arrangement": "star", "planes": "own", "most_planes": "7.5"},
    )
    assert page.status_code == 422
    assert "greatest orbit height" in text_of(page.text)
    assert re.findall(r"<option selected [^>]*>([^<]*)<", page.text) == ["Kenya", "Norway"]
    checked = re.findall(r'name="(\w+)" value="(\w+)" checked', page.text)
    assert checked == [("question", "satellites"), ("view", "open"), ("in_view", "one")] + [
        ("height", "own"),
        ("orbits", "circles"),
        ("arrangement", "star"),
        ("planes", "own"),
    ]
    values = dict(re.findall(r'<input name="(\w+)" type="number" [^>]*value="([^"]*)"', page.text))
    assert (values["lowest_km"], values["highest_km"], values["most_planes"]) == ("700", "", "7.5")

    band = {"places": "", "south_deg": "60", "north_deg": "50"}
    page = idle.post("/searches", data=band | {"use": "answers"})
    values = dict(re.findall(r'<input name="(\w+)" type="number" [^>]*value="([^"]*)"', page.text))
    assert (values["south_deg"], values["north_deg"]) == ("60", "50")
    assert 'height="-' not in page.text


def test_a_number_that_the_page_hides_is_not_looked_at(idle: TestClient) -> None:
    hidden = {"min_elevation_deg": "95", "lowest_km": "", "south_deg": "x"}
    assert "text" in idle.post("/two-views", data=hidden | {"places": "Kenya"}).json()


def test_nobody_is_ahead_of_a_job_that_has_just_started(idle: TestClient) -> None:
    address = idle.post("/searches", data={"use": "answers"}).url.path
    service = idle.app.state.service
    as_it_was_read = service.store.get(address.rpartition("/")[2])
    service.store.take_next()
    service.queue.has_changed()
    assert service.queue.now().outlook(as_it_was_read).num_ahead == 0


def test_an_undecided_search_does_not_claim_that_nothing_covers(
    idle: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = idle.post("/searches", data={"use": "text", "text": SMALL_SEARCH}).url.path
    service = idle.app.state.service
    service.store.take_next()
    service.store.finish(job.rpartition("/")[2], "done")
    assert "cannot be shown" in text_of(idle.get(job).text)  # nothing is known of a search without files

    def searched(undecided_indices: tuple[int, ...]) -> SimpleNamespace:
        altitudes = [
            SimpleNamespace(orbit_height_km=height, undecided_indices=undecided_indices, selected=None)
            for height in (1000, 1200)
        ]
        return SimpleNamespace(altitudes=altitudes)

    monkeypatch.setattr(job_folder, "search_in", lambda folder, request: searched(()))
    assert "that was tried has a coverage gap" in text_of(idle.get(job).text)
    monkeypatch.setattr(job_folder, "search_in", lambda folder, request: searched((1, 2)))
    page = text_of(idle.get(job).text)
    assert "that was tried has a coverage gap" not in page
    assert "For 4 of them it is too close to call" in page


def test_what_is_certain_is_told_apart_from_what_is_too_close_to_call(
    anna: TestClient, search: str, grid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for address in (search, grid):
        assert "too close to call" not in text_of(anna.get(address).text)
    monkeypatch.setattr(results, "_num_undecided", lambda search, smallest: 1)
    assert "certainly enough, and it is just possible that a few fewer are too" in text_of(
        anna.get(grid).text
    )


def test_a_page_without_scripts_can_send_several_places(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "places": ["", "Denmark", "New Zealand"]})
    assert "Denmark and New Zealand, minimum elevation 20°, orbit height 1000 km" in text_of(page.text)
    job = idle.get(f"/api{page.url.path}").json()
    assert "latitude_range_deg = [34.4, 57.8]" in job["configuration"]
    again = idle.get(f"/?job={job['id']}").text
    assert re.findall(r"<option selected [^>]*>([^<]*)<", again) == ["Denmark", "New Zealand"]
    assert "The same satellites cover both latitude bands" in text_of(again)
    assert "is only an example" not in re.sub(r'<p id="place-example".*?</p>', "", again)


def test_all_places_at_once_are_not_too_many(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "places": list(all_places())})
    assert re.search(r"The whole Earth, .* and \d+ more, from the South Pole to the North Pole", page.text)


def test_the_first_page_talks_about_the_places(idle: TestClient) -> None:
    def said(*places: str, **fields: str) -> str:
        answer = idle.post("/two-views", data={"places": ["", *places]} | fields).json()
        return " ".join(answer["about_band"])

    assert "cover the" in said("Greenland") and 'href="#mirror-band"' in said("Greenland")
    assert "Denmark, Norway, Sweden, Finland and Iceland" in said("The Nordic countries up to the North Pole")
    near = said("Denmark", "Norway", "Iceland")
    assert "from 54.6° north to 71.2° north. That is 7 % of the Earth" in near
    assert "Greenland (Denmark); Svalbard (Norway)" in near and "separate searches" not in near
    assert "Svalbard" not in said("Denmark", "Norway", "Greenland")
    far = said("Kenya", "Norway")
    assert "95 % of the Earth" in far and "one for Kenya and one for Norway" in far
    mirrored = said("Denmark", "New Zealand")
    assert "between 34.4° and 57.8° from the equator, north and south" in mirrored
    assert "separate searches" not in mirrored


def test_a_result_shows_the_band_and_its_mirror_image(anna: TestClient, search: str) -> None:
    page = anna.get(search).text
    assert re.findall(r'class="band ([a-z ]*?) ?" x="-181" width="362" y="([^"]*)"', page) == [
        ("mirrored", "54.6"),
        ("asked", "-57.8"),
    ]
    assert "In the south it takes in all or part of" in text_of(page)


def test_a_place_in_the_south_is_served_and_shown_there(anna: TestClient, data: Path) -> None:
    fields = {"use": "answers", "places": ["Denmark", "New Zealand"], "view": "open", "arrangement": "star"}
    job = run(anna, "/searches", fields)
    page = text_of(anna.get(job).text)
    assert "at every place between 34.4° and 57.8° from the equator, north and south" in page
    assert "The same satellites cover both latitude bands" in page
    assert "The map is empty between the two bands" in page
    folder = data / "jobs" / job.rpartition("/")[2]
    design = load_config(folder / "result/smallest_design.toml")
    assert design.latitude_range_deg == (-57.8, 57.8)
    assert design.constellation.seam_ratio is not None  # the planes are where the search had them
    summary = json.loads((folder / "simulation/summary.json").read_text(encoding="utf-8"))["summary"]
    assert summary["worst_coverage_pct"] == 100


def test_the_same_as_json(idle: TestClient) -> None:
    new = idle.post("/api/jobs", json={"configuration": SMALL_SEARCH})
    assert new.status_code == 201
    assert new.json()["state"] == "queued"
    assert new.json()["queue"] == {"num_ahead": 0, "wait_s": 0.0}
    assert idle.get("/api/queue").json() == {"num_running": 0, "num_waiting": 1}
    job = new.json()["id"]
    assert TestClient(idle.app).delete(f"/api/jobs/{job}").status_code == 422
    assert idle.delete(f"/api/jobs/{job}").json()["state"] == "cancelled"
    refused = idle.post("/api/jobs", json={"configuration": "task = 1"})
    assert (refused.status_code, "task is 1" in json.dumps(refused.json())) == (422, True)
    assert "POST /api/jobs" in text_of(idle.get("/scripts").text)


def test_a_script_can_name_places(idle: TestClient) -> None:
    listed = {place["name"]: place for place in idle.get("/api/places").json()}
    assert listed["Denmark"] == {"name": "Denmark", "south_deg": 54.6, "north_deg": 57.8}
    wanted = {"configuration": SMALL_SEARCH, "places": ["New Zealand", "Denmark"]}
    new = idle.post("/api/jobs", json=wanted).json()
    assert new["places"] == ["Denmark", "New Zealand"]
    assert tomllib.loads(new["configuration"])["latitude_range_deg"] == [34.4, 57.8]
    refused = idle.post("/api/jobs", json=wanted | {"places": ["Atlantis"]})
    assert refused.status_code == 422 and "Atlantis" in refused.json()["error"]
    simulation = (REPOSITORY / "configs/arctic_ground_stations.toml").read_text(encoding="utf-8")
    assert idle.post("/api/jobs", json=wanted | {"configuration": simulation}).status_code == 422


def test_the_usual_time_is_not_promised_beside_the_warning(idle: TestClient) -> None:
    usual = '<span id="usual-time" {}>The number mostly comes within seconds'
    assert usual.format("") in idle.get("/").text
    large = {"places": "The whole Earth", "view": "blocked", "height": "low", "in_view": "four"}
    job = idle.post("/searches", data=large | {"use": "answers"}).url.path
    page = idle.get(f"/?job={job.rpartition('/')[2]}").text
    assert usual.format("hidden") in page and "will probably be stopped after 25 minutes" in page


def test_the_first_page_claims_no_more_than_the_searches_prove(idle: TestClient) -> None:
    page = text_of(idle.get("/").text)
    assert "that your answers allow does better by a hundredth of a degree." in page
    assert "the smallest of all Walker Deltas and polar Walker Stars that your answers allow" in page


def test_a_capital_leads_to_its_country_and_no_disputed_one_does() -> None:
    places = all_places()
    assert places["Greenland"].capitals == ("Nuuk",)
    assert places["Denmark"].capitals == ("Copenhagen", "København")
    assert places["United Kingdom"].capitals == ("London",)
    assert places["Israel"].capitals == ()
    everywhere = [town for place in places.values() for town in place.capitals]
    assert len(everywhere) == len(set(everywhere)) > 180
