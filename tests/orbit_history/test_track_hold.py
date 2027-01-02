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
    LONG_ELLIPSE,
    LOW,
    MEDIUM,
    SUN_SYNCHRONOUS,
    middle_longitude_deg,
    orbit_kind,
    track_satellites,
)
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit
from walkersim.orbit_history.same_track import OnTrack, days_behind, on_one_track
from walkersim.orbit_history.track_hold import (
    cycles_per_turn,
    largest_rise_m,
    largest_step_m,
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
