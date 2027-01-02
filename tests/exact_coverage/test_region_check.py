import math
from itertools import pairwise

import numpy as np
import pytest

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region, StackOfStrips, worst_point_of_region
from walkersim.geodesy import geodetic_to_ecef
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.propagation import CircularOrbit
from walkersim.synthesis.regional.designs import RegionalWalker

TRACKS = (RepeatingTrack(15), RepeatingTrack(13), RepeatingTrack(27, 2))


def random_walker(random: np.random.Generator) -> RegionalWalker:
    num_planes, sats_per_plane = (int(number) for number in random.integers([1, 1], [12, 8]))
    return RegionalWalker(
        TRACKS[random.integers(len(TRACKS))],
        num_planes,
        sats_per_plane,
        int(random.integers(num_planes)),
        float(random.uniform(20, 160)),
        float(random.uniform(0, 360)),
    )


def elevations_deg(orbits, track, latitude_deg, longitude_deg, phase_rad):
    """The highest elevation at each of some places and phases, written out without the package's kernels."""
    place_m = geodetic_to_ecef(latitude_deg, longitude_deg)
    latitude, longitude = np.radians(latitude_deg), np.radians(longitude_deg)
    up = np.stack(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=1
    )
    highest = np.full(len(latitude), -90.0)
    for orbit in orbits:
        along = orbit.argument_of_latitude_rad + phase_rad
        node = orbit.ascending_node_rad - track.days_per_turn * phase_rad  # over the Earth, which turns east
        x, y = np.cos(along), np.sin(along) * math.cos(orbit.inclination_rad)
        satellite_m = orbit.radius_m * np.stack(
            [
                x * np.cos(node) - y * np.sin(node),
                x * np.sin(node) + y * np.cos(node),
                np.sin(along) * math.sin(orbit.inclination_rad),
            ],
            axis=1,
        )
        line = satellite_m - place_m
        sine = (line * up).sum(axis=1) / np.linalg.norm(line, axis=1)
        highest = np.maximum(highest, np.degrees(np.arcsin(sine)))
    return highest


def assert_same_lowest_margin(walker: RegionalWalker, region: Region) -> None:
    """The lowest margin of the region and that of its band, each known between two bounds, can be equal.

    The bounds are 0.001 degrees apart, and wider where a search gave up after `MAX_POINTS`."""
    of_region = walker.worst_point(region)
    of_band = check_exactly(
        walker.as_band_design(), ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
    )
    rounding_deg = 1e-9
    assert math.degrees(of_region.lower_bound) <= of_band.lowest_margin_deg + rounding_deg
    assert math.degrees(of_region.margin) >= of_band.margin_lower_bound_deg - rounding_deg


def test_no_place_and_moment_of_the_region_is_worse_than_the_worst_point():
    random = np.random.default_rng(5)
    for _ in range(25):
        walker = random_walker(random)
        south, west = random.uniform(-70, 50), random.uniform(-180, 150)
        region = Region((south, south + random.uniform(0, 15)), (west, west + random.uniform(0, 30)), 20.0)
        worst = walker.worst_point(region, tolerance_deg=0.01)
        latitude_deg = random.uniform(*region.latitude_range_deg, 20_000)
        longitude_deg = random.uniform(*region.longitude_range_deg, 20_000)
        phase_rad = random.uniform(0, 2 * np.pi * walker.track.turns, 20_000)
        sampled = elevations_deg(walker.orbits, walker.track, latitude_deg, longitude_deg, phase_rad).min()
        # A margin 0.01 degrees too high is an elevation at most 0.03 degrees too high at these heights.
        assert math.degrees(worst.elevation) <= sampled + 0.03
        (at_worst,) = elevations_deg(
            walker.orbits,
            walker.track,
            np.degrees([worst.latitude]),
            np.degrees([worst.longitude]),
            np.array([worst.phase]),
        )
        assert at_worst == pytest.approx(math.degrees(worst.elevation), abs=1e-6)


def test_all_longitudes_have_the_lowest_margin_of_the_band():
    random = np.random.default_rng(6)
    for _ in range(15):
        walker = random_walker(random)
        south = random.uniform(-70, 50)
        latitudes_deg = (south, south + random.uniform(0, 15))
        region = Region(latitudes_deg, (-180.0, 180.0), 20.0)
        of_region = worst_point_of_region(walker.orbits, walker.track, region)
        of_band = check_exactly(walker.as_band_design(), ZoneRequirement(latitudes_deg, 20.0))
        assert math.degrees(of_region.lower_bound) <= of_band.lowest_margin_deg + 1e-9
        assert math.degrees(of_region.margin) >= of_band.margin_lower_bound_deg - 1e-9


def test_a_region_as_wide_as_the_distance_between_tracks_sees_all_that_the_band_sees():
    random = np.random.default_rng(7)
    for _ in range(25):
        walker = random_walker(random)
        width_deg = walker.track.crossing_distance_deg / walker.num_tracks
        west, south = random.uniform(-180, 150), random.uniform(-70, 50)
        latitudes_deg = (south, south + random.uniform(0, 10))
        region = Region(latitudes_deg, (west, west + width_deg), 20.0)
        assert_same_lowest_margin(walker, region)


def test_that_holds_for_any_constellation_of_one_shell():
    """Satellites at random places, and a Star: a region as wide as the distance between crossings sees what
    all longitudes see. One half as wide does not, for most of them."""
    random = np.random.default_rng(8)
    num_better = 0
    for number in range(8):
        track = TRACKS[number % 2]
        inclination_deg = float(random.uniform(40, 140))
        radius_m = EARTH_RADIUS_EQUATOR_m + track.orbit_height_m(inclination_deg)
        places = random.uniform(0, 2 * math.pi, (12, 2))
        if number % 4 == 0:  # four planes over half a circle with three satellites each
            places = np.array(
                [(k * math.pi / 4, (n + k / 2) * 2 * math.pi / 3) for k in range(4) for n in range(3)]
            )
        orbits = [CircularOrbit(radius_m, math.radians(inclination_deg), *place) for place in places.tolist()]
        latitudes_deg = (35.0, 36.0)
        half, whole, everywhere = (
            worst_point_of_region(
                orbits, track, Region(latitudes_deg, (10.0, 10.0 + width_deg), 20.0), tolerance_deg=0.05
            )
            for width_deg in (track.crossing_distance_deg / 2, track.crossing_distance_deg, 360.0)
        )
        assert whole.lower_bound <= everywhere.margin + 1e-9
        assert everywhere.lower_bound <= whole.margin + 1e-9
        num_better += half.lower_bound > whole.margin
    assert num_better > 0


def test_one_track_serves_some_longitudes_better_than_others():
    walker = RegionalWalker(RepeatingTrack(15), 155, 1, 140, 50.75, 4.15)
    at_its_place = Region((-52.6, -34.4), (165.9, 178.6), 20.0)
    beside_it = Region((-52.6, -34.4), (153.9, 166.6), 20.0)
    assert walker.num_tracks == 1
    assert walker.worst_point(at_its_place).margin > walker.worst_point(beside_it).margin + math.radians(0.5)


def test_another_height_than_that_of_the_track_is_refused():
    orbit = CircularOrbit(EARTH_RADIUS_EQUATOR_m + 1000e3, 1.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="where its track repeats"):
        worst_point_of_region([orbit], RepeatingTrack(13), Region((0, 1), (0, 1), 20.0))


def test_a_region_from_east_to_west_is_refused():
    with pytest.raises(ValueError, match="west to east"):
        Region((0, 1), (20, 10), 20.0)


def test_a_stack_of_equal_strips_has_the_lowest_margin_of_the_box():
    random = np.random.default_rng(9)
    for _ in range(15):
        walker = random_walker(random)
        south, west = random.uniform(-70, 50), random.uniform(-180, 150)
        longitudes_deg = (west, west + random.uniform(0, 30))
        edges = [south, *sorted(random.uniform(south, south + 12, 3)), south + 12]
        strips = [Region(latitudes_deg, longitudes_deg, 20.0) for latitudes_deg in pairwise(edges)]
        of_stack = walker.worst_point(StackOfStrips(tuple(strips)))
        of_box = walker.worst_point(Region((south, south + 12), longitudes_deg, 20.0))
        assert of_stack.lower_bound <= of_box.margin + 1e-9
        assert of_box.lower_bound <= of_stack.margin + 1e-9


def test_no_sample_of_a_stack_is_worse_than_its_worst_point():
    random = np.random.default_rng(10)
    for _ in range(10):
        walker = random_walker(random)
        south, west = random.uniform(-70, 50), random.uniform(-180, 150)
        strips = []
        for number in range(4):  # the third one is missing, as between two islands
            first = west + random.uniform(0, 10)
            latitudes_deg = (south + 2 * number, south + 2 * number + 2)
            strips.append(Region(latitudes_deg, (first, first + random.uniform(0, 30)), 20.0))
        region = StackOfStrips((*strips[:2], strips[3]))
        worst = walker.worst_point(region, tolerance_deg=0.01)
        for strip in region.strips:
            sampled = elevations_deg(
                walker.orbits,
                walker.track,
                random.uniform(*strip.latitude_range_deg, 7000),
                random.uniform(*strip.longitude_range_deg, 7000),
                random.uniform(0, 2 * np.pi * walker.track.turns, 7000),
            ).min()
            assert math.degrees(worst.elevation) <= sampled + 0.03


def test_strips_over_another_are_refused():
    with pytest.raises(ValueError, match="south to north"):
        StackOfStrips((Region((0, 2), (0, 1), 20.0), Region((1, 3), (0, 1), 20.0)))
