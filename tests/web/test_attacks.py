"""What a security review did to the website, each attack as a test (docs/server.md says what stops it).

Where an attack was about time or memory, the test counts what the server does instead, for example how many
values it makes. A count is the same on a busy machine.
"""

import dataclasses
import io
import json
import re
import sqlite3
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import SMALL_SEARCH
from walkersim.config import EvenlySpaced, load_config, preset_path
from walkersim.config import synthesis as synthesis_config
from walkersim.web.app import create_app
from walkersim.web.settings import ServerSettings

SETTINGS = ServerSettings(threads_per_job=1)
TOO_MANY = "5000000"
OWN_HEIGHTS = {"height": "own", "lowest_km": "500", "highest_km": "1200"}


@pytest.fixture
def server(tmp_path: Path) -> TestClient:
    """A visitor of a server whose workers have not started, so that every job stays in the queue."""
    return TestClient(create_app(tmp_path, SETTINGS))


@pytest.fixture
def lengths_made(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The length of every range of values that is made while the test runs."""
    lengths, linspace = [], synthesis_config.linspace

    def noted(first: float, last: float, count: int):  # noqa: ANN202
        lengths.append(count)
        return linspace(first, last, count)

    monkeypatch.setattr(synthesis_config, "linspace", noted)
    return lengths


@pytest.mark.parametrize("address", ["/two-views", "/searches"])
@pytest.mark.parametrize(
    "fields",
    [
        OWN_HEIGHTS | {"num_heights": TOO_MANY},
        {"num_tilts": TOO_MANY},
        {"most_rings": TOO_MANY},
        {"most_per_ring": TOO_MANY},
        {"num_tilts": "1e300"},
        OWN_HEIGHTS | {"num_heights": "9999"},
    ],
)
def test_no_range_is_made_before_its_length_is_checked(
    server: TestClient, lengths_made: list[int], address: str, fields: dict[str, str]
) -> None:
    answer = server.post(address, data={"use": "answers"} | fields)
    assert "must be between" in answer.text or "This server takes at most" in answer.text
    assert max(lengths_made, default=0) < 10_000


def test_a_configuration_is_loaded_without_making_its_ranges(lengths_made: list[int], tmp_path: Path) -> None:
    path = tmp_path / "search.toml"
    text = SMALL_SEARCH.replace("[1000, 1200]", "{ first = 1000, last = 1200, count = 900000000 }")
    path.write_text(text.replace("count = 3 ", "count = 900000000 "), encoding="utf-8")
    config = load_config(path)
    assert isinstance(config.orbit_heights_km, EvenlySpaced)
    assert lengths_made == []
    path.write_text(text.replace("last = 70", "last = 700"), encoding="utf-8")
    with pytest.raises(ValueError, match="inclination_deg = 700"):
        load_config(path)


def test_a_cancelled_job_that_never_ran_pushes_out_no_result(tmp_path: Path) -> None:
    settings = dataclasses.replace(SETTINGS, max_stored_jobs=2)
    app = create_app(tmp_path, settings)
    victim, attacker = TestClient(app), TestClient(app)
    store = app.state.service.store
    result = victim.post("/api/jobs", json={"configuration": SMALL_SEARCH}).json()["id"]
    store.finish(store.take_next().id, "done")
    app.state.service.storage.tidy_after(result)

    for number in range(6):
        text = SMALL_SEARCH.replace("[8, 12]", f"[8, {13 + number}]")
        job = attacker.post("/api/jobs", json={"configuration": text}).json()["id"]
        assert attacker.delete(f"/api/jobs/{job}").json()["state"] == "cancelled"
        assert attacker.get(f"/api/jobs/{job}").status_code == 404
    last = attacker.post("/api/jobs", json={"configuration": SMALL_SEARCH.replace("60", "61")}).json()["id"]
    store.finish(store.take_next().id, "failed")
    app.state.service.storage.tidy_after(last)
    assert victim.get(f"/api/jobs/{result}").status_code == 200


def test_a_body_without_a_stated_length_is_refused_even_beside_a_stated_one(server: TestClient) -> None:
    lies = {"content-length": "5", "transfer-encoding": "chunked"}
    for method in ("POST", "GET", "DELETE"):
        answer = server.request(method, "/two-views", content=b"x" * 10, headers=lies)
        assert answer.status_code == 411
        assert answer.headers["connection"] == "close"


@pytest.mark.parametrize("address", ["/two-views", "/api/jobs"])
def test_a_body_is_counted_while_it_comes(tmp_path: Path, address: str) -> None:
    app = create_app(tmp_path, SETTINGS)
    num_taken = 0

    def endless():  # noqa: ANN202
        nonlocal num_taken
        while num_taken < 1000:
            num_taken += 1
            yield b"x" * 10_000

    answer = TestClient(app).post(address, content=endless(), headers={"content-length": "5"})
    assert answer.status_code == 413
    # The test client hands over the body in one piece; tests/web/test_server.py counts the pieces.
    assert "longer than 80000 bytes" in answer.text


def test_everything_can_be_downloaded_and_is_not_stored(tmp_path: Path) -> None:
    app = create_app(tmp_path, SETTINGS)
    client, service = TestClient(app), app.state.service
    job = client.post("/api/jobs", json={"configuration": SMALL_SEARCH}).json()["id"]
    assert client.get(f"/jobs/{job}/files/everything.zip").status_code == 404
    folder = service.storage.folder_of(job) / "result"
    folder.mkdir(parents=True)
    (folder / "large.bin").write_bytes(bytes(range(256)) * 20_000)
    service.store.take_next()
    service.store.finish(job, "done")
    answer = client.get(f"/jobs/{job}/files/everything.zip")
    with zipfile.ZipFile(io.BytesIO(answer.content)) as archive:
        assert archive.testzip() is None
        assert archive.read("walkersim/result/large.bin") == bytes(range(256)) * 20_000
    assert not list(tmp_path.rglob("*.zip"))


def test_new_cookies_do_not_fill_the_queue(tmp_path: Path) -> None:
    app = create_app(tmp_path, dataclasses.replace(SETTINGS, max_waiting_per_address=3))
    statuses = []
    for number in range(5):  # each one without a cookie
        text = SMALL_SEARCH.replace("[8, 12]", f"[8, {13 + number}]")
        attacker = TestClient(app, client=("192.0.2.1", number))
        statuses.append(attacker.post("/api/jobs", json={"configuration": text}).status_code)
    assert statuses == [201, 201, 201, 429, 429]
    newcomer = TestClient(app, client=("192.0.2.2", 1))
    assert newcomer.post("/api/jobs", json={"configuration": SMALL_SEARCH}).status_code == 201


@pytest.mark.parametrize(
    ("proxy_address", "comes_from", "is_believed"),
    [("", "192.0.2.9", False), ("127.0.0.1", "192.0.2.9", False), ("127.0.0.1", "127.0.0.1", True)],
)
def test_only_the_named_proxy_can_say_where_a_visitor_is(
    tmp_path: Path, proxy_address: str, comes_from: str, is_believed: bool
) -> None:
    settings = dataclasses.replace(SETTINGS, max_waiting_per_address=1, proxy_address=proxy_address)
    app = create_app(tmp_path, settings)

    def ask(number: int, forwarded_for: str) -> int:
        client = TestClient(app, client=(comes_from, 1))
        text = SMALL_SEARCH.replace("[8, 12]", f"[8, {13 + number}]")
        headers = {"x-forwarded-for": forwarded_for, "x-forwarded-proto": "https"}
        answer = client.post("/api/jobs", json={"configuration": text}, headers=headers)
        assert ("Secure" in answer.headers.get("set-cookie", "")) == (is_believed and answer.is_success)
        return answer.status_code

    assert ask(0, "198.51.100.1") == 201
    assert ask(1, "198.51.100.2") == (201 if is_believed else 429)
    # What a visitor wrote stands before what the proxy added, and does not count.
    assert ask(2, "203.0.113.7, 198.51.100.2") == 429


def test_looking_at_a_long_queue_reads_it_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app(tmp_path, dataclasses.replace(SETTINGS, max_waiting_per_visitor=200))
    client = TestClient(app)
    for number in range(100):
        text = SMALL_SEARCH.replace("first = 60", f"first = {30 + number / 10}")
        job = client.post("/api/jobs", json={"configuration": text}).json()["id"]
    client.get(f"/jobs/{job}")

    num_opened, connect = 0, sqlite3.connect

    def counted(*arguments, **options):  # noqa: ANN002, ANN003, ANN202
        nonlocal num_opened
        num_opened += 1
        return connect(*arguments, **options)

    monkeypatch.setattr(sqlite3, "connect", counted)
    page = client.get(f"/jobs/{job}")
    assert "99 jobs are ahead of yours" in page.text
    # The job, whether it is the visitor's, and the queue if a second has gone by: not one per job ahead.
    assert num_opened <= 3


INFINITE = ["duration_s = inf\n", "duration_s = 1e300\n"]


@pytest.mark.parametrize("line", INFINITE)
def test_a_time_without_end_is_refused(server: TestClient, line: str) -> None:
    sampled = SMALL_SEARCH.replace('"exact"', '"sampled"')
    for text in (sampled + f"[fast]\nnum_ues = 5000000\n{line}", sampled + "start_time_window_s = inf\n"):
        answer = server.post("/api/jobs", json={"configuration": text})
        assert answer.status_code == 422 and answer.json()["error"]


def test_half_a_character_is_refused(server: TestClient) -> None:
    simulation = preset_path("default_walker_delta").read_text(encoding="utf-8")
    station = '[[backhaul.ground_stations]]\nname = "\ud800"\nlatitude_deg = 55\nlongitude_deg = 0\n'
    body = json.dumps({"configuration": simulation + station}).encode()
    answer = server.post("/api/jobs", content=body, headers={"content-type": "application/json"})
    assert answer.status_code == 422
    assert "cannot be written" in answer.json()["error"]
    assert server.get("/api/queue").json()["num_waiting"] == 0


@pytest.mark.parametrize("address", ["/two-views", "/searches"])
@pytest.mark.parametrize(
    "fields", [{"num_tilts": "1e300"}, {"first_tilt_deg": "0", "last_tilt_deg": "1", "num_tilts": "2"}]
)
def test_an_impossible_answer_gives_a_sentence_and_no_error(
    server: TestClient, address: str, fields: dict[str, str]
) -> None:
    answer = server.post(address, data={"use": "answers"} | fields)
    assert answer.status_code < 500
    said = re.sub(r"</?a\b[^>]*>", "", answer.text)  # some words are links
    assert "inclinations must be between" in said or "Allow a larger inclination" in said


@pytest.mark.parametrize(
    "body",
    [
        "{",
        "[]",
        "{}",
        '{"configuration": 1}',
        '{"configuration": Infinity}',
        '{"configuration": ["\\ud800"]}',
    ],
)
def test_json_that_is_wrong_is_refused_with_a_reason(server: TestClient, body: str) -> None:
    answer = server.post("/api/jobs", content=body, headers={"content-type": "application/json"})
    assert answer.status_code == 422
    assert list(answer.json()) == ["error"] and answer.json()["error"]


def test_strange_headers_and_addresses_are_no_error(server: TestClient) -> None:
    form = {"use": "answers"}
    for origin in ("http://[", "http://[::1", "x", ""):
        assert server.post("/searches", data=form, headers={"origin": origin}).status_code == 403
    for host in ("[", "a b", "x:y", "<script>"):
        for address in ("/", "/scripts", "/queue"):
            answer = server.get(address, headers={"host": host})
            assert answer.status_code in (200, 400) and "<script>" not in answer.text
    for address in ("/?preset=%00&job=%ff", "/?job=%ED%A0%80", "/jobs/%00", "/?preset=star&preset=star"):
        assert server.get(address).status_code in (200, 404)


def test_a_damaged_result_still_shows_something(tmp_path: Path) -> None:
    app = create_app(tmp_path, SETTINGS)
    client, service = TestClient(app), app.state.service
    job = client.post("/api/jobs", json={"configuration": SMALL_SEARCH}).json()["id"]
    folder = service.storage.folder_of(job) / "result"
    folder.mkdir(parents=True)
    (folder / "designs.csv").write_text("orbit_height_km,kind\nhigh,delta\n", encoding="utf-8")
    service.store.take_next()
    service.store.finish(job, "done")
    page = client.get(f"/jobs/{job}")
    assert page.status_code == 200
    assert "cannot be shown" in page.text and "result/designs.csv" in page.text
    assert client.get("/queue").status_code == 200

    with sqlite3.connect(tmp_path / "jobs.sqlite") as database:  # as an older version may have accepted
        database.execute("UPDATE jobs SET request = replace(request, 'min_elevation_deg', 'min_angle')")
    assert "cannot be shown" in client.get(f"/jobs/{job}").text
    assert "cannot be read any more" in client.get("/queue").text


def test_links_between_all_satellites_count_as_work(server: TestClient) -> None:
    simulation = preset_path("default_walker_delta").read_text(encoding="utf-8").partition("[link]")[0]
    large = simulation.replace("num_planes = 4", "num_planes = 150").replace(
        "duration_s = 21600", "duration_s = 86400"
    )
    few_users = large.replace("num_ues = 500", "num_ues = 20")
    station = '[[backhaul.ground_stations]]\nname = "A"\nlatitude_deg = 55\nlongitude_deg = 0\n'
    links = '[backhaul.inter_satellite_links]\ntopology = "{}"\n'
    assert few_users != large != simulation
    accepted = server.post("/api/jobs", json={"configuration": few_users + station + links.format("grid")})
    assert accepted.status_code == 201, accepted.text
    refused = server.post(
        "/api/jobs", json={"configuration": few_users + station + links.format("all_in_view")}
    )
    assert refused.status_code == 422 and "linked satellites" in refused.json()["error"]


def test_what_is_a_visitors_own_is_kept_by_nobody(server: TestClient) -> None:
    job = server.post("/searches", data={"use": "answers"}).url.path
    for address in (job, "/queue", f"/api{job}", f"/?job={job.rpartition('/')[2]}"):
        assert server.get(address).headers["cache-control"] == "private, no-store"
    assert server.get("/static/style.css").headers["cache-control"] == "no-cache"


def test_a_picture_is_kept_by_the_browser_only_when_it_is_finished(tmp_path: Path) -> None:
    app = create_app(tmp_path, SETTINGS)
    client, service = TestClient(app), app.state.service
    job = client.post("/api/jobs", json={"configuration": SMALL_SEARCH}).json()["id"]
    folder = service.storage.folder_of(job) / "result"
    folder.mkdir(parents=True)
    (folder / "Globe.png").write_bytes(b"half")
    service.store.take_next()
    address = f"/jobs/{job}/files/result/Globe.png"
    assert client.get(address).headers["cache-control"] == "private, no-store"
    service.store.finish(job, "done")
    assert "max-age" in client.get(address).headers["cache-control"]


def test_the_site_is_not_closed_by_its_own_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app(tmp_path, dataclasses.replace(SETTINGS, min_free_disk_GB=1))
    client, storage = TestClient(app), app.state.service.storage
    job = client.post("/api/jobs", json={"configuration": SMALL_SEARCH}).json()["id"]
    storage.store.take_next()
    storage.store.finish(job, "done")
    text = SMALL_SEARCH.replace("60", "61")
    monkeypatch.setattr(storage, "_missing_bytes", lambda: 1000)
    assert client.post("/api/jobs", json={"configuration": text}).status_code == 429
    storage.store.record_size(job, 5000)
    assert client.post("/api/jobs", json={"configuration": text}).status_code == 201
