import math
from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim.constants import EARTH_EXTRA_TURNS_PER_DAY, EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import day_under_plane_s
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit
from walkersim.propagation import CircularOrbit, sgp4_propagator, walker_delta_orbits


@pytest.mark.parametrize(("turns", "days"), [(15, 1), (13, 1), (27, 2), (41, 3)])
@pytest.mark.parametrize("inclination_deg", [10.0, 53.0, 88.0, 110.0])
def test_a_satellite_flown_with_sgp4_comes_back_to_where_it_was(turns, days, inclination_deg):
    track = RepeatingTrack(turns, days)
    height_m = track.orbit_height_m(inclination_deg)
    orbit = CircularOrbit(EARTH_RADIUS_EQUATOR_m + height_m, math.radians(inclination_deg), 0.3, 0.2)
    repetition_s = days * float(day_under_plane_s(height_m, inclination_deg))
    start, *later = sgp4_propagator([orbit], datetime(2025, 6, 1, tzinfo=UTC)).positions_ecef(
        np.array([0.0, repetition_s, 10 * repetition_s])
    )[:, 0]
    angles_deg = [
        math.degrees(math.acos(start @ end / np.linalg.norm(start) / np.linalg.norm(end))) for end in later
    ]
    # Ten repetitions are up to 410 turns. A height 100 m off would take it 3 to 9 degrees from there.
    assert angles_deg[0] < 0.1
    assert angles_deg[1] < 0.9


def test_the_mean_height_of_published_orbits_differs_as_the_document_says():
    """Up to 7 km more near the equator, as much at 54.7 degrees, 3 km less over the poles."""
    for turns in (12, 13, 14, 15):
        differences_km = [
            (
                RepeatingOrbit(turns, 1, inclination_deg).orbit_height_m
                - RepeatingTrack(turns).orbit_height_m(inclination_deg)
            )
            / 1e3
            for inclination_deg in (0.0, 54.7356, 90.0, 180.0)
        ]
        assert 5 < differences_km[0] < 7
        assert abs(differences_km[1]) < 0.01
        assert -3.5 < differences_km[2] < -2.5
        assert 5 < differences_km[3] < 7


def test_the_earth_under_an_orbit_turns_up_to_half_an_hour_faster_or_slower():
    around_the_stars_s = 86400 / (1 + EARTH_EXTRA_TURNS_PER_DAY)
    track = RepeatingTrack(15)
    minutes = [
        (float(day_under_plane_s(track.orbit_height_m(deg), deg)) - around_the_stars_s) / 60
        for deg in (0.0, 90.0, 180.0)
    ]
    assert minutes == pytest.approx([-30, 0, 29], abs=1)


def test_a_track_that_no_orbit_repeats_is_refused():
    with pytest.raises(ValueError, match="repeats the track 17/1"):
        RepeatingTrack(17).orbit_height_m(50.0)


@pytest.mark.parametrize(
    "track", [RepeatingTrack(15), RepeatingTrack(12), RepeatingTrack(27, 2), RepeatingTrack(41, 3)]
)
def test_the_height_grows_with_the_inclination(track):
    heights_m = [track.orbit_height_m(inclination_deg) for inclination_deg in np.arange(0, 180.5, 0.5)]
    assert (np.diff(heights_m) > 0).all()


def test_the_number_of_tracks_is_that_of_different_equator_crossings():
    random = np.random.default_rng(3)
    for _ in range(200):
        track = [RepeatingTrack(13), RepeatingTrack(14), RepeatingTrack(27, 2), RepeatingTrack(41, 3)][
            random.integers(4)
        ]
        num_planes, sats_per_plane = (int(number) for number in random.integers(1, 15, 2))
        phasing = int(random.integers(num_planes))
        orbits = walker_delta_orbits(1000e3, 50.0, num_planes, sats_per_plane, phasing)
        crossings_deg = [
            math.degrees(orbit.ascending_node_rad + track.days_per_turn * orbit.argument_of_latitude_rad)
            for orbit in orbits
        ]
        within_track = np.round(np.array(crossings_deg) % track.crossing_distance_deg, 6)
        within_track[np.isclose(within_track, track.crossing_distance_deg, atol=2e-6)] = 0
        different = np.sort(within_track)
        count = 1 + int((np.diff(different) > 1e-4).sum())
        assert track.num_distinct_tracks(num_planes, sats_per_plane, phasing) == count
        assert sats_per_plane <= count * track.days


def test_turns_and_days_with_a_common_divisor_are_refused():
    with pytest.raises(ValueError, match="common divisor"):
        RepeatingTrack(28, 2)
