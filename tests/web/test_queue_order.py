"""Whose job is next, and how long the others wait."""

from walkersim.web.queue_order import (
    FinishedJob,
    History,
    WaitingRequest,
    expected_duration_s,
    expected_remaining_s,
    expected_waits_s,
    service_order,
)


def test_visitors_take_turns_however_many_jobs_one_has() -> None:
    requests = [WaitingRequest(f"anna {number}", "anna", number) for number in range(3)]
    requests += [WaitingRequest("bo 0", "bo", 10), WaitingRequest("cy 0", "cy", 11)]
    assert service_order(requests, {}, {}) == ["anna 0", "bo 0", "cy 0", "anna 1", "anna 2"]


def test_who_is_being_served_comes_after_a_newcomer() -> None:
    requests = [WaitingRequest("anna 1", "anna", 0), WaitingRequest("bo 0", "bo", 50)]
    assert service_order(requests, {"anna": History(num_running=1)}, {}) == ["bo 0", "anna 1"]


def test_waiting_counts_from_the_end_of_the_last_job() -> None:
    requests = [WaitingRequest("anna 1", "anna", 0), WaitingRequest("bo 0", "bo", 50)]
    assert service_order(requests, {"anna": History(0, 60)}, {})[0] == "bo 0"
    assert service_order(requests, {"anna": History(0, 40)}, {})[0] == "anna 1"


def test_a_job_that_two_people_want_is_done_once_at_the_earlier_turn() -> None:
    requests = [
        WaitingRequest("anna's own", "anna", 0),
        WaitingRequest("shared", "anna", 1),
        WaitingRequest("shared", "bo", 2),
    ]
    assert service_order(requests, {}, {}) == ["anna's own", "shared"]


def test_nobody_waits() -> None:
    assert service_order([], {}, {}) == []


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


def test_a_job_waits_until_a_worker_is_free() -> None:
    assert expected_waits_s([30], [10, 20, 99], num_workers=1) == [30, 40, 60]
    # Two workers: the first is free after 10 s and takes the job of 50 s, the second after 30 s that of 5 s.
    assert expected_waits_s([10, 30], [50, 5, 99], num_workers=2) == [10, 30, 35]
    assert expected_waits_s([30], [99], num_workers=2) == [0]


def test_a_job_that_is_late_ends_nobody_knows_when() -> None:
    assert expected_remaining_s(None, 5) is None
    assert expected_remaining_s(60, 20) == 40
    assert expected_remaining_s(60, 70) == 0  # a little late is not worth a word
    assert expected_remaining_s(60, 200) is None


def test_after_a_job_of_unknown_length_nothing_is_known() -> None:
    assert expected_waits_s([30], [10, None, 20], num_workers=1) == [30, 40, None]
    assert expected_waits_s([None], [10], num_workers=1) == [None]


def test_many_cookies_at_one_address_get_no_more_turns_than_one() -> None:
    requests = [WaitingRequest(f"cookie {number}", f"cookie {number}", number, "far") for number in range(9)]
    requests += [WaitingRequest("bo 0", "bo", 50, "near"), WaitingRequest("bo 1", "bo", 51, "near")]
    assert service_order(requests, {}, {})[:4] == ["cookie 0", "bo 0", "cookie 1", "bo 1"]
    served_far = {"far": History(num_running=1)}
    assert service_order(requests, {}, served_far)[:2] == ["bo 0", "cookie 0"]


def test_visitors_at_one_address_share_its_turns_fairly() -> None:
    requests = [WaitingRequest(f"anna {number}", "anna", number, "office") for number in range(3)]
    requests += [WaitingRequest("cy", "cy", 10, "office"), WaitingRequest("bo", "bo", 20, "home")]
    assert service_order(requests, {}, {}) == ["anna 0", "bo", "cy", "anna 1", "anna 2"]
