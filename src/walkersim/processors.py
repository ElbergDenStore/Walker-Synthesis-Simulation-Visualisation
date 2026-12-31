"""How many threads a computation uses when nobody says."""

import os


def threads_or_all_processors(num_threads: int | None) -> int:
    """Return `num_threads`, or one thread per processor of this machine if it is None."""
    return (os.cpu_count() or 1) if num_threads is None else num_threads
