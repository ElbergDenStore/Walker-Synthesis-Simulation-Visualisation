"""The page /health, the log, and the GPU of the server: what the owner of a server has to do with."""

import logging
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.web.conftest import SMALL_SEARCH, request_for, wait_until
from walkersim import gpu
from walkersim.config import preset_path
from walkersim.web import job_log
from walkersim.web.app import create_app
from walkersim.web.health import GRACE_s, Workforce, problems_of_queue
from walkersim.web.job_commands import commands_of
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.queue_state import QueueState
from walkersim.web.settings import ServerSettings
from walkersim.web.worker import PROGRAM

AT_WORK = Workforce(num_expected=2, num_working=2, max_job_s=300, since_look_s=0.2)
NOW = 10_000.0


def job(state: str, created_at: float, started_at: float | None = None) -> Job:
    return Job("x", request_for("one"), state, created_at, started_at, None, 1, "")


def problems(running: list[Job], waiting: list[Job], **different: float) -> str:
    workforce = Workforce(**{**vars(AT_WORK), **different})
    return " ".join(problems_of_queue(QueueState(running, waiting, {}, []), NOW, workforce))


def test_a_website_that_works_says_so_without_a_cookie(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path, ServerSettings())) as client:
        answer = client.get("/health")
        assert (answer.status_code, answer.json()["is_well"]) == (200, True)
        assert "set-cookie" not in answer.headers
        assert client.head("/health").status_code == 200


def test_the_page_counts_who_waits_and_says_what_is_wrong(tmp_path: Path) -> None:
    """The workers of this server have not been started, and its disk is too small."""
    client = TestClient(create_app(tmp_path, ServerSettings()))
    client.post("/searches", data={"use": "text", "text": SMALL_SEARCH})
    client.app.state.service.storage.settings = ServerSettings(min_free_disk_GB=1e9)
    answer = client.get("/health")
    assert (answer.status_code, answer.json()["num_waiting"]) == (503, 1)
    assert "worker has stopped" in answer.text and "no room" in answer.text


def test_a_long_queue_is_no_problem_but_a_queue_that_stands_still_is() -> None:
    running = [job("running", 0, NOW - 200)] * 2
    waiting = [job("queued", 0)] * 50
    assert problems(running, waiting) == ""
    assert problems(running[:1], waiting) == ""  # a worker is between two jobs
    assert "take a job" in problems(running[:1], waiting, since_look_s=GRACE_s + 1)
    assert problems(running, waiting, since_look_s=GRACE_s + 1) == ""  # nobody has the time to look
    assert "longer than it may" in problems(running, waiting, max_job_s=100)
    assert "worker has stopped" in problems([], [], num_working=1)


def test_the_log_has_a_line_for_a_job_that_is_over(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    job_log.log_if_over(None)
    job_log.log_if_over(job("queued", 0))
    job_log.log_if_over(Job("abc", request_for("one"), "done", 100.0, 102.0, 122.0, 1, ""))
    (line,) = caplog.messages
    assert line.startswith("job abc done: search delta exact, asked ") and line.endswith(
        "waited 2 s, ran 20 s"
    )


def test_only_what_a_gpu_can_do_is_given_to_it() -> None:
    with_gpu = ServerSettings(threads_per_job=1, device="gpu")

    def on_gpu(kind: str, text: str) -> list[str]:
        commands = commands_of(JobRequest(kind, text))
        return [command.arguments[0] for command in commands if "gpu" in command.arguments_on(with_gpu)]

    with_link = preset_path("default_walker_delta").read_text(encoding="utf-8")
    without_link = with_link.split("[link]")[0]
    assert on_gpu("simulation", with_link) == []
    assert on_gpu("simulation", without_link) == ["simulate"]
    assert on_gpu("search", SMALL_SEARCH) == ["simulate"]
    # A GPU cannot say which satellite serves whom, which two of the engineers' figures show.
    assert on_gpu("figures", without_link) == []
    simulate = commands_of(JobRequest("figures", without_link))[0]
    assert "--store-service" in simulate.arguments_on(with_gpu)


def test_a_server_does_not_start_with_a_gpu_that_is_not_there(tmp_path: Path) -> None:
    settings = tmp_path / "settings.toml"
    settings.write_text('device = "no such GPU"\n', encoding="utf-8")
    command = [*PROGRAM, "serve", "--port", "0", "--data", str(tmp_path), "--settings", str(settings)]
    ended = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert ended.returncode == 1
    assert ended.stderr.startswith("walkersim serve: ") and "docs/gpu.md" in ended.stderr


@pytest.mark.skipif(gpu._gpu is None or not gpu.devices(), reason="no OpenCL device (docs/gpu.md)")
def test_a_job_is_done_by_the_device_of_the_server(tmp_path: Path) -> None:
    """The limits of a public website hold for the driver of the device too."""
    device = gpu.devices()[0].name
    settings = ServerSettings(device=device, max_memory_GB=2, threads_per_job=1)
    with TestClient(create_app(tmp_path, settings)) as client:
        address = client.post("/searches", data={"use": "text", "text": SMALL_SEARCH}).url.path
        wait_until(lambda: client.get(f"/api{address}").json()["state"] not in ("queued", "running"), 90)
        assert client.get(f"/api{address}").json()["state"] == "done"
        assert "Map_Mean_Sats.png" in client.get(address).text
    summary = (tmp_path / address.strip("/") / "simulation/summary.json").read_text(encoding="utf-8")
    assert f'"{device}"' in summary
