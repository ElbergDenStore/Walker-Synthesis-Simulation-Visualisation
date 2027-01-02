import math

import numpy as np
import pytest

from walkersim.exact_coverage.ellipse_check import (
    EllipseConstellation,
    largest_moves_over_time_m,
    lowest_elevation,
    regular_constellation,
)
from walkersim.exact_coverage.ellipse_pattern import (
    Layout,
    Orbits,
    layouts_of,
    phases_of_one_picture,
    places_in,
    sampled_lowest_elevation_deg,
    satellites_m,
)
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_ellipse import RepeatingEllipse, highest_eccentricity
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.reference.visibility import look_angles
from walkersim.synthesis.regional.designs import RegionalWalker

TRACKS = [RepeatingTrack(1), RepeatingTrack(3, 2), RepeatingTrack(2), RepeatingTrack(4)]


def random_region(random: np.random.Generator) -> Region:
    south, west = random.uniform(-90, 70), random.uniform(-180, 180)
    height, width = random.choice([0.0, 5.0, 20.0]), random.choice([0.0, 10.0, 90.0, 360.0])
    return Region((south, south + height), (west, west + width), 0.0)


def random_constellation(random: np.random.Generator) -> EllipseConstellation:
    track = TRACKS[random.integers(len(TRACKS))]
    layouts = list(layouts_of(int(random.integers(1, 7))))
    eccentricity = random.choice([0.0, random.uniform(0, highest_eccentricity(track, 500e3))])
    ellipse = RepeatingEllipse(track, float(eccentricity), random.uniform(0, 180), random.uniform(0, 360))
    return regular_constellation(ellipse, layouts[random.integers(len(layouts))], random.uniform(0, 360))


def test_no_sample_is_below_what_is_proven() -> None:
    """Against 20 000 random places and phases for each of 40 constellations, with the package's readable
    formula for the elevation in place of the one of the check."""
    random = np.random.default_rng(5)
    for _ in range(40):
        constellation, region = random_constellation(random), random_region(random)
        lowest = lowest_elevation(constellation, region, tolerance_deg=0.05)
        assert lowest.seen_deg - 0.05 <= lowest.proven_deg <= lowest.seen_deg
        latitude_deg = random.uniform(*region.latitude_range_deg, 100)
        longitude_deg = random.uniform(*region.longitude_range_deg, 100)
        phase = np.radians(random.uniform(0, 360 * constellation.ellipse.track.turns, 200))
        elevation_deg, _, _ = look_angles(constellation.positions_m(phase), latitude_deg, longitude_deg)
        assert elevation_deg.max(axis=-1).min() >= lowest.proven_deg - 1e-9


def test_the_place_and_phase_of_the_lowest_elevation_have_it() -> None:
    random = np.random.default_rng(6)
    for _ in range(10):
        constellation, region = random_constellation(random), random_region(random)
        lowest = lowest_elevation(constellation, region, tolerance_deg=0.05)
        elevation_deg, _, _ = look_angles(
            constellation.positions_m(np.radians([lowest.phase_deg])),
            np.array([lowest.latitude_deg]),
            np.array([lowest.longitude_deg]),
        )
        assert elevation_deg.max() == pytest.approx(lowest.seen_deg, abs=1e-6)


@pytest.mark.parametrize("track", TRACKS, ids=str)
def test_circles_agree_with_the_check_for_circles(track: RepeatingTrack) -> None:
    """`region_check.py` has another bound, for circular orbits only."""
    region = Region((40.0, 65.0), (-20.0, 50.0), 10.0)
    for layout in (Layout(3, 1, 1), Layout(5, 1, 3), Layout(2, 3, 1)):
        walker = RegionalWalker(track, *layout, inclination_deg=70.0, first_node_deg=33.0)
        worst = worst_point_of_region(walker.orbits, track, region)
        mine = lowest_elevation(
            regular_constellation(RepeatingEllipse(track, 0.0, 70.0, 0.0), layout, 33.0), region
        )
        assert mine.seen_deg == pytest.approx(math.degrees(worst.elevation), abs=0.02)


def test_a_satellite_never_moves_farther_than_the_bound() -> None:
    random = np.random.default_rng(7)
    for _ in range(100):
        constellation = random_constellation(random)
        phase, half = random.uniform(0, 20, 1), random.uniform(0, 1.5, 1)
        allowed_m = largest_moves_over_time_m(constellation, phase, half)[0]
        around = constellation.positions_m(phase + np.linspace(-1, 1, 201) * half)
        moved_m = np.linalg.norm(around - constellation.positions_m(phase), axis=-1).max(axis=0)
        assert (moved_m <= allowed_m * (1 + 1e-12)).all()


def test_with_a_limit_the_search_stops_at_a_gap_or_proves_that_there_is_none() -> None:
    ellipse = RepeatingEllipse(RepeatingTrack(1), 0.6, 63.4, 270.0)
    constellation = regular_constellation(ellipse, Layout(2, 1, 1), 60.0)
    region = Region((60.0, 80.0), (-20.0, 20.0), 0.0)
    lowest = lowest_elevation(constellation, region)
    below = lowest_elevation(constellation, region, stop_below_deg=lowest.proven_deg - 1)
    assert below.proven_deg >= lowest.proven_deg - 1
    above = lowest_elevation(constellation, region, stop_below_deg=lowest.seen_deg + 1)
    assert above.proven_deg == -90 and above.seen_deg < lowest.seen_deg + 1


def test_every_layout_is_another_way_to_spread_the_satellites() -> None:
    """One for each way to spread so many points evenly over two angles: the sum of the divisors."""
    assert [len(list(layouts_of(number))) for number in (1, 2, 3, 4, 6, 12)] == [1, 3, 4, 7, 12, 28]
    spread = {
        tuple(sorted(zip(*np.round(layout.nodes_and_anomalies_rad(), 9).tolist(), strict=True)))
        for layout in layouts_of(12)
    }
    assert len(spread) == 28


def test_the_picture_repeats_after_the_stated_phase() -> None:
    random = np.random.default_rng(8)
    for _ in range(20):
        constellation = random_constellation(random)
        later = math.radians(constellation.repeats_after_deg)
        now, then = constellation.positions_m(np.array([0.3, 0.3 + later]))
        order = [np.argsort(np.round(positions @ [1.0, 2.0, 4.0])) for positions in (now, then)]
        np.testing.assert_allclose(now[order[0]], then[order[1]], atol=1.0)


def test_the_samples_of_many_orbits_are_those_of_each_constellation() -> None:
    region, track, layout = Region((30.0, 50.0), (0.0, 30.0), 0.0), RepeatingTrack(2), Layout(3, 1, 1)
    numbers = np.array([[0.2, 1.0, 4.0, 0.5], [0.7, 2.0, 1.0, 3.0]])
    places = places_in(region, 3, 3)
    satellites = satellites_m(track, layout, Orbits(*numbers.T), phases_of_one_picture(track, layout, 3.0))
    sampled = sampled_lowest_elevation_deg(satellites, places)
    for (eccentricity, *angles), lowest_sampled in zip(numbers.tolist(), sampled, strict=True):
        inclination, perigee, node = np.degrees(angles).tolist()
        ellipse = RepeatingEllipse(track, eccentricity, inclination, perigee)
        proven = lowest_elevation(regular_constellation(ellipse, layout, node), region)
        assert proven.proven_deg <= lowest_sampled < proven.seen_deg + 4
