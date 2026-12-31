"""Whose job is next, and how long the others wait."""

from walkersim.web.queue_order import (
    FinishedJob,
    VisitorHistory,
    WaitingRequest,
    expected_duration_s,
    expected_wait_s,
    service_order,
)


def test_visitors_take_turns_however_many_jobs_one_has() -> None:
    requests = [WaitingRequest(f"anna {number}", "anna", number) for number in range(3)]
    requests += [WaitingRequest("bo 0", "bo", 10), WaitingRequest("cy 0", "cy", 11)]
    assert service_order(requests, {}) == ["anna 0", "bo 0", "cy 0", "anna 1", "anna 2"]


def test_who_is_being_served_comes_after_a_newcomer() -> None:
    requests = [WaitingRequest("anna 1", "anna", 0), WaitingRequest("bo 0", "bo", 50)]
    assert service_order(requests, {"anna": VisitorHistory(num_running=1)}) == ["bo 0", "anna 1"]


def test_waiting_counts_from_the_end_of_the_last_job() -> None:
    requests = [WaitingRequest("anna 1", "anna", 0), WaitingRequest("bo 0", "bo", 50)]
    assert service_order(requests, {"anna": VisitorHistory(0, 60)})[0] == "bo 0"
    assert service_order(requests, {"anna": VisitorHistory(0, 40)})[0] == "anna 1"


def test_a_job_that_two_people_want_is_done_once_at_the_earlier_turn() -> None:
    requests = [
        WaitingRequest("anna's own", "anna", 0),
        WaitingRequest("shared", "anna", 1),
        WaitingRequest("shared", "bo", 2),
    ]
    assert service_order(requests, {}) == ["anna's own", "shared"]


def test_nobody_waits() -> None:
    assert service_order([], {}) == []


def test_a_duration_is_the_median_of_jobs_of_the_same_family_and_size() -> None:
    finished = [
        FinishedJob("search", 100, 10),
        FinishedJob("search", 200, 20),
        FinishedJob("search", 120, 60),
        FinishedJob("search", 10_000, 900),
        FinishedJob("simulation", 100, 1),
    ]
    assert expected_duration_s("search", 110, finished) == 20
    assert expected_duration_s("search", 10**7, finished) is None
    assert expected_duration_s("explanation", 100, finished) is None


def test_the_wait_ends_when_the_first_worker_is_free() -> None:
    assert expected_wait_s([30], [10, 20], num_workers=1) == 60
    # Two workers: the first is free after 10 s and takes the job of 50 s, the second after 30 s that of 5 s.
    assert expected_wait_s([10, 30], [50, 5], num_workers=2) == 35
    assert expected_wait_s([30], [], num_workers=2) == 0
