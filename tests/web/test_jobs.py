"""The jobs in their database: fair order, one job for equal requests, cancelling, a restart."""

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

import pytest

from tests.web.conftest import request_for
from walkersim.web.job_tables import TABLES
from walkersim.web.job_types import DesignChoice, JobRequest
from walkersim.web.jobs import MAX_ATTEMPTS, JobStore, QueueLimits, StoredJob
from walkersim.web.limits import Refusal, TooBusy


class Clock:
    """A clock that moves on by a second each time it is read."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        self.now += 1
        return self.now


@pytest.fixture
def store(tmp_path: Path) -> JobStore:
    limits = QueueLimits(max_waiting=6, max_waiting_per_visitor=4)
    return JobStore(tmp_path / "jobs.sqlite", program="1", limits=limits, clock=Clock())


def test_two_visitors_are_served_in_turn(store: JobStore) -> None:
    names = {store.ask(request_for(f"anna {number}"), "anna").id: f"anna {number}" for number in range(3)}
    names |= {store.ask(request_for(f"bo {number}"), "bo").id: f"bo {number}" for number in range(2)}
    predicted = [names[job.id] for job in store.now().waiting]
    served = []
    while job := store.take_next():
        served.append(names[job.id])
        store.finish(job.id, "done")
    assert served == ["anna 0", "bo 0", "anna 1", "bo 1", "anna 2"]
    assert served == predicted


def test_a_newcomer_waits_for_the_running_job_only(store: JobStore) -> None:
    for number in range(3):
        store.ask(request_for(f"anna {number}"), "anna")
    running = store.take_next()
    newcomer = store.ask(request_for("bo"), "bo")
    store.finish(running.id, "done")
    assert store.take_next().id == newcomer.id


def test_the_same_request_twice_is_one_job(store: JobStore) -> None:
    first = store.ask(request_for("same"), "anna")
    assert store.ask(request_for("same"), "bo").id == first.id
    assert [job.id for job in store.now().waiting] == [first.id]
    store.take_next()
    store.finish(first.id, "done")
    assert store.ask(request_for("same"), "cy").state == "done"
    assert [job.id for job in store.of_visitor("cy")] == [first.id]


def test_a_failed_job_can_be_asked_for_again(store: JobStore) -> None:
    first = store.ask(request_for("same"), "anna")
    store.take_next()
    store.finish(first.id, "failed", "no luck")
    assert store.get(first.id).message == "no luck"
    assert store.ask(request_for("same"), "anna").id != first.id


def test_another_version_of_the_program_does_not_reuse_results(tmp_path: Path) -> None:
    old = JobStore(tmp_path / "jobs.sqlite", program="1").ask(request_for("same"), "anna")
    assert JobStore(tmp_path / "jobs.sqlite", program="2").ask(request_for("same"), "anna").id != old.id


def test_a_job_is_cancelled_when_nobody_wants_it_any_more(store: JobStore) -> None:
    job = store.ask(request_for("same"), "anna")
    store.ask(request_for("same"), "bo")
    store.withdraw(job.id, "anna")
    assert store.get(job.id).state == "queued"
    store.withdraw(job.id, "bo")
    assert store.get(job.id) is None
    assert store.take_next() is None


def test_only_who_asked_can_cancel(store: JobStore) -> None:
    job = store.ask(request_for("mine"), "anna")
    with pytest.raises(Refusal):
        store.withdraw(job.id, "bo")
    with pytest.raises(Refusal):
        store.withdraw("no such job", "bo")
    assert store.get(job.id).state == "queued"


def test_a_cancelled_job_does_not_become_done(store: JobStore) -> None:
    job = store.ask(request_for("mine"), "anna")
    store.take_next()
    store.withdraw(job.id, "anna")
    store.finish(job.id, "done")
    assert store.get(job.id).state == "cancelled"


def test_the_queue_has_a_limit_for_each_and_for_all(store: JobStore) -> None:
    for number in range(4):
        store.ask(request_for(f"anna {number}"), "anna")
    with pytest.raises(TooBusy, match="4 jobs waiting"):
        store.ask(request_for("anna 4"), "anna")
    store.ask(request_for("anna 0"), "anna")  # an equal one is no new job
    store.ask(request_for("bo"), "bo")
    store.ask(request_for("cy"), "cy")
    with pytest.raises(TooBusy, match="queue is full"):
        store.ask(request_for("di"), "di")


def test_a_restart_loses_nothing(store: JobStore, tmp_path: Path) -> None:
    running = store.ask(request_for("running"), "anna")
    waiting = store.ask(request_for("waiting"), "anna")
    assert store.take_next().id == running.id

    after = JobStore(tmp_path / "jobs.sqlite", program="1")
    after.queue_interrupted_again()
    assert [job.id for job in after.now().waiting] == [running.id, waiting.id]
    assert after.is_wanted_by(running.id, "anna")


def test_a_job_that_stops_the_server_each_time_is_given_up(store: JobStore) -> None:
    job = store.ask(request_for("deadly"), "anna")
    for _ in range(MAX_ATTEMPTS):
        assert store.take_next().id == job.id
        store.queue_interrupted_again()
    assert store.get(job.id).state == "failed"


def test_an_orderly_stop_is_no_failed_attempt(store: JobStore) -> None:
    job = store.ask(request_for("long"), "anna")
    for _ in range(MAX_ATTEMPTS + 1):
        store.take_next()
        store.give_back(job.id)
    store.queue_interrupted_again()
    assert store.get(job.id).state == "queued"


def test_only_jobs_that_are_over_can_be_forgotten(store: JobStore) -> None:
    jobs = [store.ask(request_for(str(number)), "anna") for number in range(3)]
    store.finish(store.take_next().id, "done")
    store.take_next()
    store.record_size(jobs[0].id, 1000)
    assert store.stored() == [StoredJob(jobs[0].id, True, 1000)]
    store.forget([job.id for job in jobs])
    assert [job.id for job in store.of_visitor("anna")] == [jobs[2].id, jobs[1].id]


def test_new_cookies_do_not_pass_the_limits_of_an_address(tmp_path: Path) -> None:
    limits = QueueLimits(max_waiting_per_address=2, max_requests_per_address_per_hour=3)
    store = JobStore(tmp_path / "jobs.sqlite", limits=limits, clock=Clock())
    first = store.ask(request_for("0"), "cookie 0", "far")
    store.ask(request_for("1"), "cookie 1", "far")
    with pytest.raises(TooBusy, match="2 jobs .* from your internet connection are waiting"):
        store.ask(request_for("2"), "cookie 2", "far")
    # A job that exists takes no place in the queue, but each new cookie is a row in the file.
    assert store.ask(request_for("0"), "cookie 3", "far").id == first.id
    with pytest.raises(TooBusy, match="within an hour"):
        store.ask(request_for("0"), "cookie 4", "far")
    assert store.ask(request_for("0"), "cookie 3", "far").id == first.id  # the same person again
    assert store.ask(request_for("2"), "bo", "near").state == "queued"
    store.clock.now += 3600
    assert store.ask(request_for("0"), "cookie 4", "far").id == first.id


def test_addresses_take_turns_as_predicted(tmp_path: Path) -> None:
    store = JobStore(tmp_path / "jobs.sqlite", clock=Clock())
    for number in range(4):
        store.ask(request_for(f"far {number}"), f"cookie {number}", "far")
    for number in range(2):
        store.ask(request_for(f"near {number}"), "bo", "near")
    predicted = [job.id for job in store.now().waiting]
    served = []
    while job := store.take_next():
        served.append(job)
        store.finish(job.id, "done")
    assert [job.id for job in served] == predicted
    names = [job.request.configuration.splitlines()[0] for job in served]
    assert names == ["# far 0", "# near 0", "# far 1", "# near 1", "# far 2", "# far 3"]


def test_a_file_of_an_older_version_is_brought_up_to_date(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite"
    with sqlite3.connect(path) as database:
        old = TABLES.replace(",\n    num_bytes INTEGER NOT NULL DEFAULT 0", "")
        old = old.replace("    address TEXT NOT NULL DEFAULT '',\n", "")
        database.executescript(old)
        assert "address" not in old and "num_bytes" not in old
    job = JobStore(path).ask(request_for("new"), "anna", "far")
    assert JobStore(path).get(job.id) == job


def test_a_request_comes_back_as_it_was(store: JobStore) -> None:
    request = JobRequest(
        "explanation", "x = 1", design=DesignChoice(1000.0, 4, 13, 76.3, None), places=("Greenland",)
    )
    job = store.ask(request, "anna")
    assert store.get(job.id).request == request


def test_a_job_of_an_older_version_keeps_its_place(store: JobStore) -> None:
    job = store.ask(request_for("a"), "anna")
    with sqlite3.connect(store.path) as database:
        for stored, places in (("Norway", ("Norway",)), (None, ())):
            old = asdict(request_for("a")) | {"place": stored}
            del old["places"]
            database.execute("UPDATE jobs SET request = ?", [json.dumps(old)])
            database.commit()
            assert store.get(job.id).request.places == places
