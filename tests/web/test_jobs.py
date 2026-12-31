"""The jobs in their database: fair order, one job for equal requests, cancelling, a restart."""

from pathlib import Path

import pytest

from tests.web.conftest import request_for
from walkersim.web.job_types import DesignChoice, JobRequest
from walkersim.web.jobs import MAX_ATTEMPTS, JobStore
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
    return JobStore(
        tmp_path / "jobs.sqlite", program="1", max_waiting=6, max_waiting_per_visitor=4, clock=Clock()
    )


def test_two_visitors_are_served_in_turn(store: JobStore) -> None:
    names = {store.ask(request_for(f"anna {number}"), "anna").id: f"anna {number}" for number in range(3)}
    names |= {store.ask(request_for(f"bo {number}"), "bo").id: f"bo {number}" for number in range(2)}
    predicted = [names[job.id] for job in store.waiting()]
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
    assert [job.id for job in store.waiting()] == [first.id]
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
    assert store.get(job.id).state == "cancelled"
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
    assert [job.id for job in after.waiting()] == [running.id, waiting.id]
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


def test_the_oldest_finished_jobs_are_forgotten_and_no_others(store: JobStore) -> None:
    jobs = [store.ask(request_for(str(number)), "anna") for number in range(4)]
    for _ in range(3):
        store.finish(store.take_next().id, "done")
    assert store.forget_oldest(2) == [jobs[0].id]
    assert store.get(jobs[0].id) is None
    assert [job.id for job in store.of_visitor("anna")] == [jobs[3].id, jobs[2].id, jobs[1].id]


def test_a_request_comes_back_as_it_was(store: JobStore) -> None:
    request = JobRequest(
        "explanation", "x = 1", design=DesignChoice(1000.0, 4, 13, 76.3, None), place="Greenland"
    )
    job = store.ask(request, "anna")
    assert store.get(job.id).request == request
