import math

import numpy as np
import pytest

from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import (
    Layout,
    Orbits,
    layouts_of,
    lowest_elevation_deg,
    places_in,
    satellites_m,
)
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional_ellipses.none_covers import largest_moves_m, settle
from walkersim.synthesis.regional_ellipses.orbit_kinds import PERIODS, OrbitKind

NORTH = Region((60.0, 80.0), (-20.0, 40.0), 30.0)


def test_no_orbit_of_a_box_has_a_satellite_farther_away_than_the_bound() -> None:
    """Random boxes, and in each the corners and random orbits."""
    random = np.random.default_rng(1)
    for _ in range(200):
        track = list(PERIODS.values())[random.integers(len(PERIODS))]
        layout = Layout(3, 1, int(random.integers(3)))
        middle = np.array([random.uniform(0.05, 0.6), *random.uniform(0, 3.1, 1), *random.uniform(0, 6, 2)])
        half = 10 ** random.uniform(-4, -0.5) * random.uniform(0, 1, 4)
        half[0] = min(half[0], middle[0])
        half[random.integers(4)] = 0.0
        if random.random() < 0.2:
            middle[0] = half[0] = 0.0
        phase = random.uniform(0, 20, 5)
        satellites = satellites_m(track, layout, Orbits(*middle[:, np.newaxis]), phase)
        distance_m = np.linalg.norm(satellites, axis=-1)
        allowed_m = largest_moves_m(track, layout, phase, middle[np.newaxis], half[np.newaxis], distance_m)
        corners = np.array(np.meshgrid(*[[-1, 1]] * 4)).reshape(4, -1).T
        for offset in (*corners, *random.uniform(-1, 1, (20, 4))):
            orbit = middle + offset * half
            other = satellites_m(track, layout, Orbits(*orbit[:, np.newaxis]), phase)
            moved_m = np.linalg.norm(other - satellites, axis=-1)
            assert (moved_m <= allowed_m + 1e-3).all()


@pytest.mark.parametrize("shape", ["circle", "still apogee", "held apogee"])
@pytest.mark.parametrize("num_sats", [1, 2, 3])
def test_a_verdict_agrees_with_many_orbits_tried_one_by_one(shape, num_sats) -> None:
    """Where nothing is said to serve, the best of 3000 random orbits leaves a gap. Where an orbit is given,
    its own check says that it serves."""
    random = np.random.default_rng(num_sats)
    for track in (RepeatingTrack(1), RepeatingTrack(2)):
        kind = OrbitKind(track, shape)
        for layout in layouts_of(num_sats):
            for limits in kind.limits(layout):
                settled = settle(track, layout, NORTH, limits)
                if settled.serving is None and settled.is_settled:
                    orbits = Orbits(*random.uniform(*limits.T, (3000, 4)).T)
                    lowest = lowest_elevation_deg(track, layout, orbits, places_in(NORTH, 5, 5), 3.0)
                    assert lowest.max() < NORTH.min_elevation_deg
                elif settled.serving is not None:
                    eccentricity, *angles = settled.serving.tolist()
                    inclination, perigee, node = map(math.degrees, angles)
                    ellipse = RepeatingEllipse(track, eccentricity, inclination, perigee)
                    constellation = regular_constellation(ellipse, layout, node)
                    lowest = lowest_elevation(constellation, NORTH)
                    assert lowest.proven_deg >= NORTH.min_elevation_deg - 0.01


def test_two_satellites_serve_from_a_24_hour_ellipse_and_one_never_does() -> None:
    kind = OrbitKind(RepeatingTrack(1), "still apogee")
    (one,), (limits, _) = list(layouts_of(1)), kind.limits(Layout(1, 1, 0))
    assert settle(kind.track, one, NORTH, limits).serving is None
    limits, _ = kind.limits(Layout(2, 1, 1))
    assert settle(kind.track, Layout(2, 1, 1), NORTH, limits).serving is not None
