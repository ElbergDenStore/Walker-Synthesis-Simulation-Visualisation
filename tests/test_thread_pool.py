"""The thread pool of the C++ core, called with Python functions."""

import threading

import pytest

from walkersim import _core


@pytest.mark.parametrize("num_threads", [1, 2, 4])
@pytest.mark.parametrize("num_items", [0, 1, 3, 500])
def test_every_item_runs_exactly_once(num_threads: int, num_items: int) -> None:
    items = []
    _core.parallel_for(num_items, items.append, num_threads)
    assert sorted(items) == list(range(num_items))


def test_one_thread_is_the_calling_thread() -> None:
    threads = set()
    _core.parallel_for(20, lambda item: threads.add(threading.get_ident()), 1)
    assert threads == {threading.get_ident()}


def test_items_run_at_the_same_time() -> None:
    """Each item waits for the three others, which only ends if four run at once."""
    all_four = threading.Barrier(4, timeout=30)
    _core.parallel_for(4, lambda item: all_four.wait(), 4)


@pytest.mark.parametrize("num_threads", [1, 4])
def test_an_error_in_an_item_reaches_the_caller(num_threads: int) -> None:
    finished = []

    def fail_at_five(item: int) -> None:
        if item == 5:
            raise KeyError("item five")
        finished.append(item)

    with pytest.raises(KeyError, match="item five"):
        _core.parallel_for(50, fail_at_five, num_threads)
    assert len(finished) == 49


def test_zero_threads_are_refused() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        _core.parallel_for(1, print, 0)
