import math

import numpy as np
import pytest

from walkersim.exact_coverage.ellipse_check import lowest_elevation, regular_constellation
from walkersim.exact_coverage.ellipse_pattern import (
    Layout,
    Orbits,
    layouts_of,
    phases_of_one_picture,
    places_in,
    sampled_lowest_elevation_deg,
    satellites_m,
)
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse, repeating_semi_major_axis_m
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES
from walkersim.synthesis.regional_ellipses.best_design import trial_design
from walkersim.synthesis.regional_ellipses.follow_up import KIND_NAMED
from walkersim.synthesis.regional_ellipses.none_covers import (
    largest_moves_between_orbits_m,
    settle,
    step_to_a_circle_m,
)
from walkersim.synthesis.regional_ellipses.orbit_kinds import PERIODS, OrbitKind
from walkersim.synthesis.regional_ellipses.tables import region_of

NORTH = Region((60.0, 80.0), (-20.0, 40.0), 20.0)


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
        elif random.random() < 0.3:
            half[0] = middle[0] = min(middle[0], 0.35)  # down to the circle
        phase = random.uniform(0, 20, 5)
        satellites = satellites_m(track, layout, Orbits(*middle[:, np.newaxis]), phase)
        distance_m = np.linalg.norm(satellites, axis=-1)
        allowed_m = largest_moves_between_orbits_m(
            track, layout, phase, middle[np.newaxis], half[np.newaxis], distance_m
        )
        corners = np.array(np.meshgrid(*[[-1, 1]] * 4)).reshape(4, -1).T
        for offset in (*corners, *random.uniform(-1, 1, (20, 4))):
            orbit = middle + offset * half
            other = satellites_m(track, layout, Orbits(*orbit[:, np.newaxis]), phase)
            moved_m = np.linalg.norm(other - satellites, axis=-1)
            assert (moved_m <= allowed_m + 1e-3).all()


@pytest.mark.parametrize("shape", ["circle", "still apogee", "held apogee"])
@pytest.mark.parametrize("num_sats", [1, 2, 3])
@pytest.mark.parametrize("track", [RepeatingTrack(1), RepeatingTrack(2)], ids=str)
def test_every_layout_is_settled_as_many_orbits_tried_one_by_one_say(shape, num_sats, track) -> None:
    """Where nothing is said to serve, the best of 3000 random orbits leaves a gap. Where an orbit is given,
    its own check says that it serves. None of these cases is too close to call."""
    random = np.random.default_rng(num_sats)
    kind = OrbitKind(track, shape)
    for layout in layouts_of(num_sats):
        for limits in kind.limits(layout):
            settled = settle(track, layout, NORTH, limits, most_boxes=200_000)
            assert settled.is_settled, (layout, limits)
            if settled.serving is None:
                orbits = Orbits(*random.uniform(*limits.T, (3000, 4)).T)
                satellites = satellites_m(track, layout, orbits, phases_of_one_picture(track, layout, 3.0))
                lowest_deg = sampled_lowest_elevation_deg(satellites, places_in(NORTH, 5, 5))
                assert lowest_deg.max() < NORTH.min_elevation_deg
            else:
                eccentricity, *angles = settled.serving.tolist()
                inclination, perigee, node = map(math.degrees, angles)
                ellipse = RepeatingEllipse(track, eccentricity, inclination, perigee)
                lowest = lowest_elevation(regular_constellation(ellipse, layout, node), NORTH)
                assert lowest.proven_deg >= NORTH.min_elevation_deg - 0.01


def test_two_satellites_serve_from_a_24_hour_ellipse_and_one_never_does() -> None:
    kind = OrbitKind(RepeatingTrack(1), "still apogee")
    for limits in kind.limits(Layout(1, 1, 0)):
        settled = settle(kind.track, Layout(1, 1, 0), NORTH, limits)
        assert settled.is_settled and settled.serving is None
    for limits in kind.limits(Layout(2, 1, 1)):
        assert settle(kind.track, Layout(2, 1, 1), NORTH, limits).serving is not None


def test_with_too_few_boxes_a_layout_stays_open() -> None:
    kind = OrbitKind(RepeatingTrack(1), "still apogee")
    limits, _ = kind.limits(Layout(1, 1, 0))
    settled = settle(kind.track, Layout(1, 1, 0), NORTH, limits, most_boxes=10)
    assert not settled.is_settled and settled.serving is None


def test_an_optimiser_finds_no_smaller_constellation_than_the_stored_numbers() -> None:
    """For 6 random numbers of `fewest.csv` with one satellite fewer, every layout."""
    numbers = [
        row
        for row in read_rows(TABLES / "fewest.csv")
        if row["orbit"] in KIND_NAMED and row["num_sats"] in ("2", "3", "4", "5") and not row["undecided"]
    ]
    chosen = np.random.default_rng(0).choice(len(numbers), 6, replace=False)
    for row in (numbers[number] for number in chosen):
        kind, region = KIND_NAMED[row["orbit"]], region_of(row)
        for layout in layouts_of(int(row["num_sats"]) - 1):
            for limits in kind.limits(layout):
                tried = trial_design(kind, layout, region, limits)
                assert tried.lowest.proven_deg < region.min_elevation_deg, row


def test_the_step_from_an_ellipse_to_a_circle_is_within_its_bound() -> None:
    for track in PERIODS.values():
        for inclination_deg in np.linspace(0, 180, 19):
            circle, ellipse = repeating_semi_major_axis_m(track, np.array([0.0, 1e-9]), inclination_deg)
            assert abs(circle - ellipse) <= step_to_a_circle_m(ellipse, 1e-9)
