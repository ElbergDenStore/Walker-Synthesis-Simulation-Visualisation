"""Every page, asked for without a browser, around one real search with its real commands."""

import html
import io
import json
import re
import sys
import tomllib
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import SMALL_SEARCH, wait_until
from walkersim.config import SynthesisConfig, load_config
from walkersim.config.result_folder import SEARCH, content_of
from walkersim.web import job_folder
from walkersim.web.app import create_app
from walkersim.web.settings import ServerSettings

REPOSITORY = Path(__file__).parents[2]
SETTINGS = ServerSettings(threads_per_job=2)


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
    """The address of a finished search."""
    return run(anna, "/searches", {"use": "text", "text": SMALL_SEARCH})


def run(client: TestClient, address: str, form: dict[str, str]) -> str:
    """Send a form, wait for its job, and return the address of the job."""
    page = client.post(address, data=form)
    assert page.status_code == 200, page.text
    job = page.url.path
    wait_until(lambda: client.get(f"/api{job}").json()["state"] not in ("queued", "running"), 60)
    state = client.get(f"/api{job}").json()
    assert state["state"] == "done", state["message"]
    return job


def text_of(page: str) -> str:
    """Return the words on a page."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def test_the_first_page_needs_no_word_of_the_trade(idle: TestClient) -> None:
    page = idle.get("/")
    assert page.status_code == 200
    everyone = text_of(page.text.split('<details class="more">')[0])
    for word in ("Walker", "TOML", "config", "UE", "inclination", "elevation", "phasing", "latitude"):
        assert not re.search(rf"\b{word}\b", everyone, re.IGNORECASE), word
    assert "Greenland" in everyone


def test_one_click_queues_the_example(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "place": "Greenland"})
    assert page.url.path.startswith("/jobs/")
    assert "You are next" in text_of(page.text)
    assert "Greenland, 1000 km up" in text_of(page.text)


def test_the_result_is_said_in_words_and_in_numbers(anna: TestClient, search: str) -> None:
    page = text_of(anna.get(search).text)
    assert re.search(
        r"\d+ satellites \d rings of \d+ satellites, tilted [\d.]+° against the equator, 1200 km up", page
    )
    assert "every place from 54.6° north to 57.8° north always has a satellite at least 10° above" in page
    assert "Why not fewer?" in page
    assert "walkersim synthesize numerical configuration.toml --output result" in page
    assert re.search(r"\d+/\d/\d", page)


def test_every_picture_and_file_on_the_page_can_be_opened(anna: TestClient, search: str) -> None:
    addresses = set(re.findall(rf'(?:src|href)="({search}/files/[^"]+)"', anna.get(search).text))
    assert {address.rpartition("/")[2] for address in addresses} >= {
        "Smallest_Constellations.png",
        "designs.csv",
        "1200km.toml",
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
    folder = tmp_path / "walkersim/result"
    assert content_of(folder) == SEARCH
    assert isinstance(load_config(folder / "config.toml"), SynthesisConfig)


def test_another_design_is_simulated_and_a_smaller_one_explained(anna: TestClient, search: str) -> None:
    simulation = run(anna, f"{search}/simulate", {"orbit_height_km": "1000"})
    assert "Always a satellite in view" in text_of(anna.get(simulation).text)
    assert "Map_Mean_Sats.png" in anna.get(simulation).text

    form = re.search(
        r'<form method="post" action="[^"]+/explain">.*?</form>', anna.get(search).text, re.DOTALL
    )[0]
    explanation = run(anna, f"{search}/explain", dict(re.findall(r'name="(\w+)" value="([^"]*)"', form)))
    page = text_of(anna.get(explanation).text)
    assert "are not enough" in page and "The worst gap is at latitude" in page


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


def test_the_same_question_by_someone_else_is_answered_at_once(bo: TestClient, search: str) -> None:
    page = bo.post("/searches", data={"use": "text", "text": f"# mine\n{SMALL_SEARCH}"})
    assert page.url.path == search
    assert "Why not fewer?" in page.text


def test_a_search_without_a_result_says_what_to_change(anna: TestClient) -> None:
    text = SMALL_SEARCH.replace("[2, 4]", "[2, 2]").replace("[8, 12]", "[1, 2]")
    page = text_of(anna.get(run(anna, "/searches", {"use": "text", "text": text})).text)
    assert "No constellation was found" in page and "let the satellites fly higher" in page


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
        "/searches", data={"use": "text", "text": f'"{script}" = 1\n{SMALL_SEARCH}', "place": script}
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
    names = "errors.txt configuration.toml ../../jobs.sqlite %2e%2e/%2e%2e/jobs.sqlite /etc/passwd "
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
    for address in ("/", "/queue", "/settings", "/scripts", "/static/style.css", "/nowhere"):
        answer = idle.get(address)
        assert "default-src 'none'" in answer.headers["content-security-policy"]
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert not re.search(r'(?:src|href)="(?:https?:)?//', answer.text)
        assert "set-cookie" not in answer.headers  # only who asks for a job gets one


def test_there_is_no_cookie_until_a_job_is_queued(idle: TestClient) -> None:
    assert "set-cookie" not in idle.post("/two-views", data={"place": "Denmark"}).headers
    assert "set-cookie" not in idle.post("/searches", data={"most_rings": "1"}).headers
    queued = idle.post("/searches", data={"place": "Denmark"}, follow_redirects=False)
    assert "set-cookie" in queued.headers


def test_the_cookie_is_random_and_a_strange_one_is_replaced(idle: TestClient) -> None:
    answer = idle.post("/searches", data={}, headers={"cookie": "visitor=' OR 1=1"}, follow_redirects=False)
    assert re.search(r"visitor=[\w-]{22}; HttpOnly;.*SameSite=lax", answer.headers["set-cookie"])


def test_the_queue_of_one_visitor_is_limited(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path, ServerSettings(max_waiting_per_visitor=1)))
    assert client.post("/searches", data={"use": "answers", "place": "Denmark"}).status_code == 200
    refused = client.post("/searches", data={"use": "answers", "place": "Norway"})
    assert refused.status_code == 429
    assert "You have 1 jobs waiting" in refused.text


def test_a_full_disk_takes_no_jobs(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path, ServerSettings(min_free_disk_GB=1e9)))
    assert client.post("/searches", data={"use": "answers"}).status_code == 429


def test_the_form_and_the_text_follow_each_other(idle: TestClient) -> None:
    made = idle.post("/two-views", data={"place": "Denmark", "view": "blocked"}).json()
    assert tomllib.loads(made["text"])["min_elevation_deg"] == 30
    back = idle.post("/two-views", data={"changed": "text", "text": made["text"], "place": "Denmark"}).json()
    assert back["answers"] == made["answers"]
    assert (
        "cannot show"
        in idle.post("/two-views", data={"changed": "text", "text": SMALL_SEARCH}).json()["note"]
    )
    assert "whole number" in idle.post("/two-views", data={"most_rings": "1.5"}).json()["problem"]


@pytest.mark.parametrize(
    "address", ["/?preset=regional_delta", "/?preset=default_walker_delta", "/?preset=nothing"]
)
def test_a_preset_is_a_starting_point(idle: TestClient, address: str) -> None:
    assert idle.get(address).status_code == 200


def test_both_arrangements_lead_to_the_list(idle: TestClient) -> None:
    page = idle.post("/searches", data={"use": "answers", "place": "Denmark", "arrangement": "both"})
    assert page.url.path == "/queue"
    assert "Denmark, 1000 km up, rings over the poles" in text_of(page.text)


def test_an_impossible_explanation_is_refused(anna: TestClient, search: str) -> None:
    form = {"orbit_height_km": "1000", "num_planes": "3", "sats_per_plane": "9", "inclination_deg": "65"}
    for wrong in (
        {"num_planes": "nan"},
        {"num_planes": "9999999"},
        {"orbit_height_km": "1"},
        {"phasing": "--draw"},
    ):
        assert anna.post(f"{search}/explain", data=form | wrong).status_code == 422
    assert anna.post(f"{search}/simulate", data={"orbit_height_km": "../x"}).status_code == 422


def test_a_refused_form_comes_back_as_it_was_sent(idle: TestClient) -> None:
    sent = {"place": "Kenya", "view": "open", "height": "own", "lowest_km": "700", "highest_km": ""}
    page = idle.post("/searches", data=sent | {"use": "answers", "arrangement": "star", "num_tilts": "7.5"})
    assert page.status_code == 422
    assert "greatest height" in text_of(page.text)
    assert re.search(r"<option selected [^>]*>Kenya<", page.text)
    checked = re.findall(r'name="(\w+)" value="(\w+)" checked', page.text)
    assert checked == [("view", "open"), ("height", "own"), ("arrangement", "star")]
    values = dict(re.findall(r'<input name="(\w+)" type="number" [^>]*value="([^"]*)"', page.text))
    assert (values["lowest_km"], values["highest_km"], values["num_tilts"]) == ("700", "", "7.5")

    band = {"place": "", "south_deg": "60", "north_deg": "50"}
    page = idle.post("/searches", data=band | {"use": "answers"})
    values = dict(re.findall(r'<input name="(\w+)" type="number" [^>]*value="([^"]*)"', page.text))
    assert (values["south_deg"], values["north_deg"]) == ("60", "50")
    assert 'height="-' not in page.text


def test_a_number_that_the_page_hides_is_not_looked_at(idle: TestClient) -> None:
    hidden = {"min_elevation_deg": "95", "lowest_km": "", "south_deg": "x"}
    assert "text" in idle.post("/two-views", data=hidden | {"place": "Kenya"}).json()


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
    assert "None of the combinations keeps" in text_of(idle.get(job).text)
    heights = [SimpleNamespace(orbit_height_km=height, undecided_indices=(1, 2)) for height in (1000, 1200)]
    monkeypatch.setattr(job_folder, "heights_done", lambda folder: heights)
    page = text_of(idle.get(job).text)
    assert "None of the combinations keeps" not in page
    assert "4 of them could not be decided" in page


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
