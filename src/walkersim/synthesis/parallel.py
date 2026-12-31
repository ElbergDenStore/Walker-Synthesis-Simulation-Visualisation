"""Many independent calls of one function, shared out over several processors.

Processes do the work, not threads: a check of one candidate is many short NumPy operations, and Python lets
only one thread at a time start one.
"""

import multiprocessing
import os
import threading
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import partial
from multiprocessing.connection import wait
from typing import Any

from walkersim.processors import threads_or_all_processors

ITEMS_PER_BATCH = 32
"""How many items a process takes at a time, at most. Affects only the speed."""
BATCHES_PER_PROCESS = 4
"""Few items are cut into at least so many batches per process, if there are as many. Then a process that got
the quick ones takes more, instead of waiting for the others. A batch costs 0.2 ms to hand out."""

MapInOrder = Callable[[Callable[[Any], Any], Sequence[Any]], list[Any]]


@contextmanager
def parallel_map(num_processes: int | None) -> Iterator[MapInOrder]:
    """Give a function `(function, items) -> results`, with the results in the order of the items.

    `num_processes` None means one per processor. With 1, everything happens in this process.
    """
    num_processes = threads_or_all_processors(num_processes)
    if num_processes == 1:
        yield lambda function, items: [function(item) for item in items]
        return
    # "fork" starts at once and lets a script search without an `if __name__ == "__main__"`.
    with ProcessPoolExecutor(
        num_processes, mp_context=multiprocessing.get_context("fork"), initializer=_end_with_the_parent
    ) as processes:
        yield partial(_map_in_batches, processes, BATCHES_PER_PROCESS * num_processes)


def _map_in_batches(
    processes: ProcessPoolExecutor, least_batches: int, function: Callable[[Any], Any], items: Sequence[Any]
) -> list[Any]:
    """Batches take every n-th item, because items that take long are often neighbours."""
    num_batches = max(-(-len(items) // ITEMS_PER_BATCH), min(least_batches, len(items)))
    batches = [items[first::num_batches] for first in range(num_batches)]
    results: list[Any] = [None] * len(items)
    for first, batch_results in enumerate(processes.map(partial(_apply_to_each, function), batches)):
        results[first::num_batches] = batch_results
    return results


def _apply_to_each(function: Callable[[Any], Any], batch: Sequence[Any]) -> list[Any]:
    return [function(item) for item in batch]


def _end_with_the_parent() -> None:
    """Make this process end when the one that started it is killed; it would wait for work for ever."""

    def end_after_parent() -> None:
        wait([multiprocessing.parent_process().sentinel])
        os._exit(1)

    threading.Thread(target=end_after_parent, daemon=True).start()
