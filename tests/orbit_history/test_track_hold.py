"""Finding held tracks, on satellites that never flew. The low ones are flown with the `sgp4` package."""

from dataclasses import replace

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.held_tables import smallest_arc_deg, system_name
from walkersim.orbit_history.held_tracks import (
    GEOSTATIONARY,
    INCLINED_24_HOURS,
    LEFT_ALONE,
    LONG_ELLIPSE,
    LOW,
    MEDIUM,
    SUN_SYNCHRONOUS,
    WORKED_THEN,
    WORKING,
    TrackedSatellite,
    middle_longitude_deg,
    orbit_kind,
    track_satellites,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit
from walkersim.orbit_history.same_track import OnTrack, days_behind, on_one_track
from walkersim.orbit_history.systems import turns_per_day
from walkersim.orbit_history.track_hold import (
    LIMITS,
    HeldCycle,
    Limits,
    TrackHistory,
    best_held_cycle,
    chance_of_any_cycle,
    cycles_per_turn,
    largest_rise_m,
    largest_step_m,
    num_steps,
    sidereal_angle_deg,
    track_history,
)

NOBODY = Payload("MADE UP 1", "NOBODY", "+", "2024-01-01")
DAYS = 200


def low_orbit(height_m: float, inclination_deg: float) -> CircularOrbit:
    return CircularOrbit(EARTH_RADIUS_EQUATOR_m + height_m, np.radians(inclination_deg), 1.0, 0.5)


def test_a_track_that_repeats_is_found_and_one_3_km_higher_is_not():
    # SGP4 has terms after J2, which the height of `RepeatingOrbit` leaves out; they ask for some metres
    wanted = RepeatingOrbit(43, 3, 66.0)
    heights_m = wanted.orbit_height_m + np.array([0.0, 3000.0])
    sets = fly([low_orbit(height, 66.0) for height in heights_m], DAYS)
    repeating, other = track_satellites(sets, {0: NOBODY, 1: NOBODY})
    assert (repeating.cycle.turns, repeating.cycle.days) == (43, 3)
    assert repeating.turns_per_day == pytest.approx(43 / 3, abs=2e-4)
    assert repeating.cycle.band_deg < 1
    assert repeating.is_held
    assert not other.is_held


def test_the_longitude_of_the_track_is_where_the_satellite_crosses_the_equator():
    """A satellite with a round orbit, at its node over 20 degrees east at the moment of its set."""
    day = 20000.25
    node_deg = float((sidereal_angle_deg(np.array([day])) + 20)[0] % 360)
    one = np.ones(2)
    sets = ElementSets(
        one, day + np.array([0, 1e-3]), 14 * one, 0 * one, 50 * one, node_deg * one, 0 * one, 0 * one
    )
    assert track_history(sets).longitude_deg(14, 1)[0] == pytest.approx(20, abs=1e-6)


def test_a_fall_is_no_rise():
    """A satellite lowered by 400 m at once, as a storm does, and one raised by as much."""
    orbits = [low_orbit(500e3, 53.0), low_orbit(500e3, 53.0)]
    sets = fly(orbits, 40)
    is_late = sets.day > np.median(sets.day)
    per_metre = 1.5 / (EARTH_RADIUS_EQUATOR_m + 500e3)
    change = np.where(sets.satellite == 0, 400, -400) * per_metre * is_late
    sets = replace(sets, mean_motion_turns_per_day=sets.mean_motion_turns_per_day * (1 + change))
    lowered, raised = (sets.select(sets.satellite == number) for number in (0, 1))
    assert largest_step_m(lowered) == pytest.approx(400, abs=20)
    assert largest_rise_m(lowered) < 20
    assert largest_rise_m(raised) == pytest.approx(400, abs=20)


def test_every_fraction_is_counted_once():
    # Between two whole numbers with up to 4 days: the whole number itself, 1/2, 1/3, 2/3, 1/4, 3/4
    assert cycles_per_turn(4) == 6


def with_rate(turns_per_day: float, num_days: int = 337) -> TrackHistory:
    """A satellite that keeps its turns per day exactly, with a set every day."""
    day = np.arange(num_days, dtype=float)
    return TrackHistory(day, turns_per_day * 360 * day, 360 * day)


def test_the_chance_is_how_often_satellites_with_any_rate_pass():
    """2000 satellites with turns per day drawn at random. Without the other cycles, 2.7 % of them passed."""
    rates = np.random.default_rng(5).uniform(13.5, 14.5, 2000)
    num_passed = sum(LIMITS.allow(best_held_cycle(with_rate(rate))) for rate in rates)
    assert num_passed / 2000 == pytest.approx(LIMITS.most_chance, abs=0.006)


def test_the_chance_of_one_cycle_alone_is_its_width():
    limits = Limits(longest_cycle_days=1)
    assert chance_of_any_cycle(0.001, 14.2, 337, limits) == pytest.approx(0.001, rel=1e-9)
    # With 30 days to try, the same closeness is several times as likely
    assert chance_of_any_cycle(0.001, 14.2, 337) > 0.003


def test_a_track_must_keep_within_ten_degrees_and_a_quarter_of_the_distance():
    assert LIMITS.band_deg(1) == 10
    assert LIMITS.band_deg(15) == 6
    assert LIMITS.allow(HeldCycle(15, 1, 0.0, 5.99, 0.0099))
    assert not LIMITS.allow(HeldCycle(15, 1, 0.0, 6.01, 0.0099))
    assert not LIMITS.allow(HeldCycle(15, 1, 0.0, 5.99, 0.0101))


def satellite(**changes) -> TrackedSatellite:
    """A dead one in a low orbit, with a track that stood still, with some of it changed."""
    dead = Payload("OLD 1", "NOBODY", "-", "1980-01-01")
    values = dict(
        number=1, payload=dead, kind=LOW, days_seen=337, turns_per_day=14.0, semi_major_axis_m=7.2e6,
        eccentricity=0.0, inclination_deg=66.0, largest_step_m=0.0, largest_rise_m=0.0, num_steps=0,
        axis_spread_m=0.0, longitude_of_apogee_deg=0.0, cycle=HeldCycle(1, 1, 30.0, 0.1, 0.001),
        history=with_rate(14.0),
    )  # fmt: skip
    return TrackedSatellite(**(values | changes))


def test_who_flies_a_satellite():
    assert satellite().state == LEFT_ALONE
    assert satellite(payload=NOBODY).state == WORKING
    # In low orbits only a rise counts, elsewhere every large step
    assert satellite(largest_step_m=5000).state == LEFT_ALONE
    assert satellite(largest_rise_m=101).state == WORKED_THEN
    assert satellite(kind=MEDIUM, largest_step_m=1001).state == WORKED_THEN
    assert satellite(kind=MEDIUM, largest_step_m=999).state == LEFT_ALONE


@pytest.mark.parametrize(
    ("longitude_deg", "band_deg", "is_flown"),
    [(30.0, 0.5, True), (30.0, 1.1, False), (76.0, 0.5, False), (256.0, 0.5, False), (80.0, 0.5, True)],
)
def test_standing_still_over_the_equator_shows_an_engine_but_at_two_longitudes(
    longitude_deg, band_deg, is_flown
):
    cycle = HeldCycle(1, 1, longitude_deg, band_deg, 0.001)
    assert satellite(kind=GEOSTATIONARY, cycle=cycle).is_flown == is_flown


def test_a_satellite_seen_too_briefly_is_not_judged():
    sets = fly([low_orbit(700e3, 66.0)], 145)
    assert track_satellites(sets, {0: NOBODY}) == []


def test_steps_are_counted_one_by_one():
    sets = fly([low_orbit(700e3, 66.0)], 60)
    per_metre = 1.5 / (EARTH_RADIUS_EQUATOR_m + 700e3)
    raised_m = 200.0 * (sets.day > sets.day[20]) + 300.0 * (sets.day > sets.day[40])
    sets = replace(
        sets, mean_motion_turns_per_day=sets.mean_motion_turns_per_day * (1 - per_metre * raised_m)
    )
    assert num_steps(sets, 100.0) == 2
    assert num_steps(sets, 250.0) == 1


def test_a_held_ellipse_is_found_with_its_turns_per_day():
    """Two turns a day at the critical inclination, by the rates of J2 that the program uses for real ones."""
    day = 20000 + np.arange(0, 200, 1.37)
    one = np.ones(len(day))
    eccentricity, inclination_deg = 0.7, 63.4349
    mean_motion = 2.0061221  # which the rates make 2 turns a day
    probe = ElementSets(
        one, day, mean_motion * one, eccentricity * one, inclination_deg * one, 0 * one, 270 * one, 0 * one
    )
    node_deg = 40 + probe.node_rate_deg_per_day() * (day - day[0])
    anomaly_deg = 360 * mean_motion * (day - day[0])
    sets = replace(probe, node_deg=node_deg % 360, mean_anomaly_deg=anomaly_deg % 360)
    (found,) = track_satellites(sets, {1: NOBODY})
    assert found.kind == LONG_ELLIPSE
    assert (found.cycle.turns, found.cycle.days) == (2, 1)
    assert found.turns_per_day == pytest.approx(float(turns_per_day(sets)[0]), abs=1e-6)
    assert found.cycle.band_deg < 0.1
    assert found.is_held


def test_the_layout_of_glonass_puts_all_satellites_on_one_track():
    """Three planes 120 degrees apart, eight satellites 45 degrees apart in each, and 15 degrees more from
    plane to plane (GPS World, "GLONASS: Past, present and future")."""
    longitudes = [
        on_track(45.0 * slot + 15 * plane, -120.0 * plane).longitude_deg((17, 8))
        for plane in range(3)
        for slot in range(8)
    ]
    assert smallest_arc_deg(np.array(longitudes), 360 / 17) == pytest.approx(0, abs=1e-9)


def test_tracks_are_one_if_they_are_closer_than_a_twentieth():
    cycle = (14, 1)  # passes 25.7 degrees apart
    first = on_track(0.0, 0.0)
    assert on_one_track([first, on_track(0.0, -1.28, "B")], cycle) != []
    assert on_one_track([first, on_track(0.0, -1.29, "B")], cycle) == []


def test_the_kind_follows_from_the_numbers():
    assert orbit_kind(1.0001, 0.0, 0.1, 0) == GEOSTATIONARY
    assert orbit_kind(1.0, 0.0, 29.0, 0) == INCLINED_24_HOURS
    assert orbit_kind(1.0, 0.075, 5.0, 0) == INCLINED_24_HOURS
    assert orbit_kind(2.0, 0.7, 63.4, 0) == LONG_ELLIPSE
    assert orbit_kind(2.0, 0.01, 55.0, 0) == MEDIUM
    assert orbit_kind(14.5, 0.001, 98.2, 0.985) == SUN_SYNCHRONOUS
    assert orbit_kind(14.5, 0.001, 53.0, -4.5) == LOW


def test_names_of_one_system_agree():
    assert system_name("NAVSTAR 43 (USA 132)") == system_name("NAVSTAR 86 (USA 585)") == "NAVSTAR"
    assert system_name("COSMOS 2552 (EKS 5)") == "EKS"
    assert system_name("COSMOS 2456 [GLONASS-M]") == "GLONASS"
    assert system_name("QZS-1R (MICHIBIKI-1R)") == "QZS"


def test_angles_go_around():
    assert smallest_arc_deg(np.array([1.0, 20.0, 2.0]), 21.0) == pytest.approx(3.0)
    assert middle_longitude_deg(np.array([359.0, 1.0, 2.0])) == pytest.approx(1.0)


def on_track(turned_deg: float, earth_turned_deg: float, name: str = "A") -> OnTrack:
    return OnTrack(Payload(name, "NOBODY", "+", "2024-01-01"), turned_deg, earth_turned_deg, 700.0, 98.2)


@pytest.mark.parametrize("behind_days", [-7.0, -0.25, 0.0, 3.0, 8.0])
def test_how_far_a_satellite_follows_another(behind_days):
    """The one behind stands where the first stood so many turns of the Earth before."""
    cycle = (233, 16)
    first = on_track(100.0, 50.0)
    second = on_track(100.0 - 360 * behind_days * 233 / 16, 50.0 - 360 * behind_days, "B")
    assert second.longitude_deg(cycle) == pytest.approx(first.longitude_deg(cycle), abs=1e-6)
    assert days_behind(first, second, cycle) == pytest.approx(behind_days, abs=1e-6)
    assert on_one_track([first, second], cycle) == [[first, second]]


def test_tracks_on_both_sides_of_the_full_distance_are_one():
    cycle = (14, 1)
    west, east = on_track(0.0, 0.1), on_track(0.0, -0.1, "B")
    beside = on_track(0.0, -12.0, "C")
    assert on_one_track([west, east, beside], cycle) == [[west, east]]
