"""Ground tracks that repeat and that do not, and what it takes to keep orbits in step."""

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history import synchronising
from walkersim.orbit_history.daily import daily_elements
from walkersim.orbit_history.ground_tracks import (
    crossing_longitudes_deg,
    largest_gap_deg,
    measured_rates,
    nearest_repeat,
    satellites_seen,
)
from walkersim.propagation import walker_delta_orbits

DAYS = np.arange(FIRST_DAY, FIRST_DAY + 28)
INCLINATION_deg = 53.05


def turns_at(height_m: float):
    orbits = walker_delta_orbits(height_m, INCLINATION_deg, num_planes=2, sats_per_plane=1, phasing=0)
    daily = daily_elements(fly(orbits, len(DAYS)), DAYS)
    return daily, measured_rates(daily).turns_per_day


def height_that_repeats_daily() -> float:
    """Return the height at which a made-up satellite goes around exactly 15 times a day, by secant steps."""
    low, high = 480e3, 500e3
    turns_low, turns_high = turns_at(low)[1], turns_at(high)[1]
    for _ in range(4):
        height = high + (15 - turns_high) * (high - low) / (turns_high - turns_low)
        low, turns_low, high, turns_high = high, turns_high, height, turns_at(height)[1]
    return high


def test_a_track_that_repeats_leaves_gaps_and_another_does_not():
    repeating_m = height_that_repeats_daily()
    daily, turns = turns_at(repeating_m)
    assert nearest_repeat(turns, 10).turns == 15 * nearest_repeat(turns, 10).days
    assert nearest_repeat(turns, 1).miss_deg < 1e-3
    assert largest_gap_deg(crossing_longitudes_deg(daily, 0)) == pytest.approx(360 / 15, abs=0.5)

    # 20 km higher the track moves 1.5 degrees a day, so 16 days fill the 24 degrees.
    daily, turns = turns_at(repeating_m + 20e3)
    assert largest_gap_deg(crossing_longitudes_deg(daily, 0)) < 3


def test_a_wrong_height_moves_a_repeating_track_as_calculated():
    repeating_m = height_that_repeats_daily()
    _, turns = turns_at(repeating_m + 500)
    calculated = synchronising.track_drift_deg_per_day(repeating_m, INCLINATION_deg, 500)
    # Higher is slower: the crossing comes late, when the Earth has turned on, so further west.
    assert calculated < 0
    assert nearest_repeat(turns, 1).miss_deg == pytest.approx(-calculated, rel=0.01)


def test_two_shells_of_different_inclination_stay_together_at_the_matching_height():
    other_m = synchronising.matching_height_m(547.5e3, 53.05, 53.22)
    shells = [
        daily_elements(fly(walker_delta_orbits(height_m, i, 3, 2, 0), 28), DAYS)
        for height_m, i in ((547.5e3, 53.05), (other_m, 53.22), (547.5e3, 53.22))
    ]
    rates = [measured_rates(daily).node_deg_per_day for daily in shells]
    # The formula has J2 alone. What it leaves out moves them by less than 0.1 degrees in a year.
    assert rates[1] == pytest.approx(rates[0], abs=2.5e-4)
    unmatched = synchronising.plane_drift_deg_per_day(547.5e3, 53.05, 547.5e3, 53.22)
    assert rates[2] - rates[0] == pytest.approx(unmatched, rel=1e-2)


def test_allowed_errors_undo_the_drifts_they_come_from():
    height_m = synchronising.height_error_for_planes_m(547e3, 53, allowed_deg=1, days=365)
    drift = synchronising.plane_drift_deg_per_day(547e3, 53, 547e3 + height_m, 53)
    assert abs(drift) * 365 == pytest.approx(1, rel=0.01)
    inclination_deg = synchronising.inclination_error_for_planes_deg(547e3, 53, 1, 365)
    drift = synchronising.plane_drift_deg_per_day(547e3, 53, 547e3, 53 + inclination_deg)
    assert abs(drift) * 365 == pytest.approx(1, rel=0.01)
    height_m = synchronising.height_error_for_place_m(547e3, 53, 1, 30)
    assert abs(synchronising.slip_deg_per_day(547e3, 547e3 + height_m, 53)) * 30 == pytest.approx(1, rel=0.01)
    height_m = synchronising.height_error_for_track_m(547e3, 53, 1, 30)
    drift = synchronising.track_drift_deg_per_day(547e3, 53, height_m)
    assert abs(drift) * 30 == pytest.approx(1, rel=0.01)


def test_drag_moves_a_satellite_ahead_as_calculated():
    """Against SGP4 with drag switched on."""
    orbits = walker_delta_orbits(547e3, INCLINATION_deg, num_planes=1, sats_per_plane=3, phasing=0)
    daily = daily_elements(fly(orbits, 10, np.array([0, 0, 1e-3])), DAYS[:10])
    loss_m_per_day = (daily.orbit_height_m[0, 2] - daily.orbit_height_m[-1, 2]) / 9
    ahead = daily.argument_of_latitude_deg[:, 2] - daily.argument_of_latitude_deg[:, 0]
    moved = (ahead[-1] - ahead[0]) % 360
    # The height known at the first midnight is already a little lower than the height at the start.
    began_lower = synchronising.slip_deg_per_day(547e3, daily.orbit_height_m[0, 2], INCLINATION_deg) * 9
    calculated = synchronising.place_lost_to_drag_deg(547e3, INCLINATION_deg, loss_m_per_day, 9)
    assert moved == pytest.approx(calculated + began_lower, rel=0.05)


def test_the_satellites_seen_are_counted_where_they_are():
    """Satellites over the equator, all around it: everybody there sees them, nobody in the far north."""
    radius_m = EARTH_RADIUS_EQUATOR_m + 1200e3
    orbits = [CircularOrbit(radius_m, np.radians(0.5), 0.0, angle) for angle in np.radians(range(0, 360, 10))]
    daily = daily_elements(fly(orbits, 2), DAYS[:2])
    seen = satellites_seen(daily, np.array([0, 70]), np.array([-90, 0, 90]), 10, sample_time_s=600)
    assert seen.mean.shape == (2, 2, 3)
    assert seen.fewest[:, 0].min() >= 3
    assert seen.mean[:, 1].max() == 0
