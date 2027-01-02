import warnings
from multiprocessing import get_context

import numpy as np

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.train_cover import TrainGrid


def test_the_search_leaves_no_thread_that_a_fork_could_hang_on():
    """`synthesis/parallel.py` copies the process, and Python warns if it has threads then. The ones of the
    matrix library end by themselves before a fork."""
    track, place = RepeatingTrack(13), Region((35.0, 35.0), (10.0, 10.0), 20.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _fork()  # whatever was left by others before would show here
        ShareBound(track, place)
        grid = TrainGrid(track, place, 44.0, 3, [(35.0, 10.0)])
        grid.with_fewer(grid.completed([]), 10, np.random.default_rng(0))
        _fork()


def _fork() -> None:
    process = get_context("fork").Process(target=print)
    process.start()
    process.join()
