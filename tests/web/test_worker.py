"""The worker, with a program that stands in for `walkersim`."""

import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from tests.web.conftest import request_for, wait_until
from walkersim.config import preset_path
from walkersim.web.job_types import Job, JobRequest
from walkersim.web.jobs import JobStore
from walkersim.web.processes import PROCESS_NUMBER, stop_left_over_process
from walkersim.web.settings import ServerSettings
from walkersim.web.storage import Storage
from walkersim.web.worker import ERRORS, NO_ROOM, OUTDATED, UNEXPECTED, Workers, message_for_visitor

FOREVER = "time.sleep(600)"
StandIn = Callable[[str], tuple[str, ...]]


@pytest.fixture
def store(tmp_path: Path) -> JobStore:
    return JobStore(tmp_path / "jobs.sqlite")


@pytest.fixture
def start(tmp_path: Path, store: JobStore, stand_in: StandIn) -> Iterator[Callable[..., Workers]]:
    """Return a function that starts workers whose commands run the given lines of Python."""
    started = []

    def make(body: str, **settings: float) -> Workers:
        (tmp_path / "jobs").mkdir(exist_ok=True)
        limits = ServerSettings(**settings)
        workers = Workers(store, Storage(store, tmp_path / "jobs", limits), limits, stand_in(body))
        workers.start()
        started.append(workers)
        return workers

    yield make
    for workers in started:
        workers.stop()


def is_over(store: JobStore, job: Job) -> bool:
    return store.get(job.id).is_over


def test_a_job_runs_its_commands_in_its_own_folder(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(request_for("one"), "anna")
    start("", threads_per_job=2)
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).state == "done"
    folder = tmp_path / "jobs" / job.id
    # The commands that draw a design are left out, because the stand-in has written none.
    assert (folder / "starts.txt").read_text().splitlines() == [
        "synthesize grid configuration.toml --output result --no-candidates --verbose --threads 2",
        "synthesize designs result",
    ]
    assert (folder / "printed-1.txt").read_text() == "said by the program\n"
    assert (folder / "configuration.toml").read_text() == job.request.configuration


def test_a_search_is_told_how_long_it_may_take_and_leaves_time_for_the_pictures(
    store: JobStore, start: Callable, tmp_path: Path
) -> None:
    text = preset_path("greenland").read_text(encoding="utf-8")
    job = store.ask(JobRequest("search", text), "anna")
    start("", max_minutes=10, threads_per_job=1)
    wait_until(lambda: is_over(store, job))
    assert (tmp_path / "jobs" / job.id / "starts.txt").read_text().splitlines() == [
        "synthesize numerical configuration.toml --output result --threads 1 --max-minutes 8.5"
    ]


def test_a_job_of_an_older_version_is_not_run(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(replace(request_for("one"), is_outdated=True), "anna")
    start("")
    wait_until(lambda: is_over(store, job))
    assert (store.get(job.id).state, store.get(job.id).message) == ("failed", OUTDATED)


def test_a_failure_is_told_in_the_words_of_the_command(store: JobStore, start: Callable) -> None:
    job = store.ask(request_for("one"), "anna")
    start('sys.exit("walkersim synthesize grid: /home/owner/data/x.toml is too small")')
    wait_until(lambda: is_over(store, job))
    assert (store.get(job.id).state, store.get(job.id).message) == ("failed", "x.toml is too small")


def test_a_traceback_is_not_shown(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(request_for("one"), "anna")
    start('raise RuntimeError("secret")')
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).message == UNEXPECTED
    assert "secret" in (tmp_path / "jobs" / job.id / ERRORS).read_text()


def test_a_job_without_end_is_stopped(store: JobStore, start: Callable) -> None:
    job = store.ask(request_for("one"), "anna")
    start(FOREVER, max_minutes=0.01)
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).state == "failed"
    assert "Stopped after 0.01 minutes" in store.get(job.id).message


def test_a_search_that_must_be_stopped_keeps_what_it_has_written(store: JobStore, start: Callable) -> None:
    """It mostly ends by itself, but a proof can take longer than what is left."""
    job = store.ask(JobRequest("search", preset_path("greenland").read_text(encoding="utf-8")), "anna")
    start(f'pathlib.Path("result/heights").mkdir(parents=True)\n{FOREVER}', max_minutes=0.02)
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).state == "done"


def test_cancelling_stops_the_process(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(request_for("one"), "anna")
    workers = start(FOREVER)
    number = tmp_path / "jobs" / job.id / PROCESS_NUMBER
    wait_until(lambda: number.exists() and number.read_text())
    process = int(number.read_text())
    store.withdraw(job.id, "anna")
    wait_until(lambda: job.id not in workers.doing)
    with pytest.raises(ProcessLookupError):
        os.kill(process, 0)
    assert store.get(job.id).state == "cancelled"


def test_a_job_that_was_running_when_the_server_stopped_runs_again(
    store: JobStore, start: Callable, tmp_path: Path
) -> None:
    job = store.ask(request_for("one"), "anna")
    first = start(FOREVER)
    wait_until(lambda: (tmp_path / "jobs" / job.id / "starts.txt").exists())
    first.stop()
    assert store.get(job.id).state == "queued"
    start("")
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).state == "done"
    assert len((tmp_path / "jobs" / job.id / "starts.txt").read_text().splitlines()) == 3


@pytest.mark.skipif(sys.platform != "linux", reason="memory and file size are limited on Linux only")
@pytest.mark.parametrize(
    "body", ["x = bytearray(3 * 1024**3)", "open('big', 'wb').truncate(3 * 1024**3)"], ids=["memory", "file"]
)
def test_too_much_memory_or_too_large_a_file_ends_the_job(
    store: JobStore, start: Callable, body: str
) -> None:
    job = store.ask(request_for("one"), "anna")
    start(f"time.sleep(0.5)\n{body}", max_memory_GB=1, max_file_GB=1)
    wait_until(lambda: is_over(store, job))
    assert store.get(job.id).state == "failed"


@pytest.mark.skipif(sys.platform != "linux", reason="memory is measured on Linux only")
def test_the_memory_limit_is_for_all_processes_of_a_job_together(store: JobStore, start: Callable) -> None:
    """Three processes of about 250 MB each: none is above the limit of 500 MB, but together they are."""
    job = store.ask(request_for("one"), "anna")
    child = "import time; x = bytearray(b'x' * 230_000_000); time.sleep(600)"
    start_child = f"import subprocess; subprocess.Popen([sys.executable, '-c', {child!r}])\n"
    start(3 * start_child + FOREVER, max_memory_GB=0.5)
    wait_until(lambda: is_over(store, job), 60)
    assert "more than 0.5 GB of memory" in store.get(job.id).message


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux has this number")
def test_the_system_ends_a_job_before_the_website(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(request_for("one"), "anna")
    start(FOREVER)
    number = tmp_path / "jobs" / job.id / PROCESS_NUMBER
    wait_until(lambda: number.exists() and number.read_text())
    assert Path(f"/proc/{number.read_text()}/oom_score_adj").read_text().strip() == "1000"


def test_a_job_does_not_start_on_a_full_disk(store: JobStore, start: Callable, tmp_path: Path) -> None:
    job = store.ask(request_for("one"), "anna")
    start("", min_free_disk_GB=1e9)
    wait_until(lambda: is_over(store, job))
    assert (store.get(job.id).state, store.get(job.id).message) == ("failed", NO_ROOM)
    assert not (tmp_path / "jobs" / job.id).exists()


def test_two_workers_run_two_jobs_at_once(store: JobStore, start: Callable) -> None:
    for name in ("one", "two"):
        store.ask(request_for(name), "anna")
    start(FOREVER, num_workers=2)
    wait_until(lambda: len(store.now().running) == 2)


def test_old_results_are_deleted_with_their_folders(store: JobStore, start: Callable, tmp_path: Path) -> None:
    jobs = [store.ask(request_for(str(number)), "anna") for number in range(3)]
    start("", max_stored_jobs=1)
    wait_until(lambda: store.get(jobs[2].id) and is_over(store, jobs[2]))
    wait_until(lambda: [path.name for path in (tmp_path / "jobs").iterdir()] == [jobs[2].id])


@pytest.mark.skipif(sys.platform != "linux", reason="the folder of a process is read from /proc")
def test_a_process_left_behind_is_stopped_only_if_it_is_ours(tmp_path: Path) -> None:
    ours, other = tmp_path / "ours", tmp_path / "other"
    for folder in (ours, other):
        folder.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-c", FOREVER.join(["import time; ", ""])], cwd=ours, start_new_session=True
    )
    try:
        for folder in (ours, other):
            (folder / PROCESS_NUMBER).write_text(str(process.pid))
        stop_left_over_process(other)
        time.sleep(0.1)
        assert process.poll() is None
        stop_left_over_process(ours)
        assert process.wait(5) == -signal.SIGKILL
    finally:
        process.kill()


def test_the_message_is_the_last_that_a_command_said() -> None:
    errors = "warning in /usr/lib/x.py\nwalkersim view: first\n"
    errors += "walkersim synthesize explain: no 1/2 of /a/b/c.toml\n"
    assert message_for_visitor(errors) == "no 1/2 of c.toml"
    assert message_for_visitor("Killed") == UNEXPECTED
