import math

import numpy as np
import pytest

from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.irregular import can_spare_a_satellite, places_on_the_edge
from walkersim.synthesis.regional.simulated_check import uncovered_samples
from walkersim.synthesis.regional.train_cover import Train, TrainGrid

TRACK = RepeatingTrack(13)
PLACE = Region((35.0, 35.0), (10.0, 10.0), 20.0)


def test_what_covers_the_places_covers_them_for_ever():
    grid = TrainGrid(TRACK, PLACE, 44.0, 3, places_on_the_edge(PLACE))
    first = grid.completed([])
    fewer = grid.with_fewer(first, 500, np.random.default_rng(0))
    assert len(fewer) < len(first)
    orbits = grid.orbits(fewer)
    worst = worst_point_of_region(orbits, TRACK, PLACE, sats_per_track=3, tolerance_deg=1.0, stop_at_gap=True)
    assert worst.lower_bound >= 0
    assert uncovered_samples(orbits, TRACK, PLACE) == 0


def test_a_train_that_starts_later_covers_the_same_earlier():
    grid = TrainGrid(TRACK, PLACE, 44.0, 2, places_on_the_edge(PLACE))
    step = math.radians(1)
    here, ahead = (grid.orbits([Train(5, position)]) for position in (0, 7))
    for first, second in zip(here, ahead, strict=True):
        moved = (second.argument_of_latitude_rad - first.argument_of_latitude_rad) % (2 * math.pi)
        turned = (first.ascending_node_rad - second.ascending_node_rad) % (2 * math.pi)
        assert moved == pytest.approx(7 * step)
        assert turned == pytest.approx(7 * step * TRACK.days_per_turn)


def test_the_simulation_sees_the_gap_that_a_missing_satellite_leaves():
    walker = RegionalWalker(TRACK, 27, 1, 14, 39.55, 10.0)
    everywhere_open = [
        uncovered_samples(walker.orbits[1:], TRACK, PLACE),
        uncovered_samples(walker.orbits, TRACK, PLACE),
    ]
    assert everywhere_open[0] > 0
    assert everywhere_open[1] == 0


def test_a_satellite_can_be_spared_where_there_are_too_many_and_not_where_there_are_just_enough():
    assert can_spare_a_satellite(RegionalWalker(TRACK, 27, 1, 14, 39.55, 10.0), PLACE) is False
    assert can_spare_a_satellite(RegionalWalker(TRACK, 10, 6, 1, 44.0, 0.0), PLACE) is True
