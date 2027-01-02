import math

import numpy as np
import pytest

from tests.exact_coverage.test_region_check import elevations_deg
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.propagation import CircularOrbit
from walkersim.synthesis.regional.share_bound import ShareBound, best_weights


def test_no_satellite_is_in_view_for_a_larger_share_than_the_bound_allows():
    """Satellites on random tracks, followed step by step over a whole repetition, near the best
    inclination."""
    random = np.random.default_rng(2)
    track, latitude_deg = RepeatingTrack(13), 35.0
    bound = ShareBound(track, Region((latitude_deg, latitude_deg), (0.0, 0.0), 20.0))
    best_deg = bound.best_inclination_deg(0, 90)
    shares = []
    phases = (np.arange(26_000) + 0.5) * 2 * np.pi * track.turns / 26_000
    for _ in range(40):
        inclination_deg = float(random.uniform(best_deg - 1, best_deg + 1))
        radius_m = EARTH_RADIUS_EQUATOR_m + track.orbit_height_m(inclination_deg)
        orbit = CircularOrbit(radius_m, math.radians(inclination_deg), float(random.uniform(0, 7)), 0.0)
        places = np.full((2, len(phases)), [[latitude_deg], [0.0]])
        shares.append((elevations_deg([orbit], track, *places, phases) >= 20).mean())
    limit = bound.up_to_height(track.orbit_height_m(best_deg + 1))
    assert 1 / max(shares) >= limit
    assert 1 / max(shares) == pytest.approx(limit, rel=0.04)  # so the bound is not far too low


def test_a_wide_region_has_the_bound_of_its_band():
    track = RepeatingTrack(14)
    bounds = [
        ShareBound(track, Region((40.0, 45.0), (0.0, width_deg), 20.0)).up_to_height(900e3)
        for width_deg in (0.0, 10.0, track.crossing_distance_deg, 200.0)
    ]
    assert bounds[0] <= bounds[1] * 1.001 <= bounds[2] * 1.02
    assert bounds[2] == bounds[3]


def test_a_place_that_no_satellite_ever_sees_cannot_be_served():
    bound = ShareBound(RepeatingTrack(14), Region((80.0, 80.0), (0.0, 0.0), 20.0))
    assert math.isinf(bound.between(0, 40))


def test_no_other_weights_give_a_smaller_largest_share():
    """If tracks are mixed instead of places, so that the smallest share of any place is largest, the same
    number comes out (the minimax theorem). No weights of the places can be below it."""
    random = np.random.default_rng(0)
    for _ in range(50):
        num_places, num_cells = (int(number) for number in random.integers([1, 1], [30, 200]))
        shares = random.random((num_places, num_cells)) * (random.random((num_places, num_cells)) < 0.6)
        shares[:, 0] += 0.01
        weights, mixture = best_weights(shares), best_weights(1.1 - shares.T)
        assert weights.sum() == pytest.approx(1)
        assert (weights @ shares).max() == pytest.approx((shares @ mixture).min(), rel=1e-9)
