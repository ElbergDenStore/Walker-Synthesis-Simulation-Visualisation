"""How many threads or processes a computation uses."""

import os


def threads_or_all_processors(num_threads: int | None) -> int:
    """Return `num_threads`, or one thread per processor of this machine if it is None.

    Fewer than 1 is a ValueError. What takes long or writes files calls this first.
    """
    if num_threads is None:
        return os.cpu_count() or 1
    if num_threads < 1:
        raise ValueError(f"the number of threads is {num_threads}, expected at least 1")
    return num_threads
