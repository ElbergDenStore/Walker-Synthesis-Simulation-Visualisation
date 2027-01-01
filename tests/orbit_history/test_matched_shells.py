"""Keeping the planes, or the satellites, or both, of two shells of different inclination together."""

import numpy as np
import pytest

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.daily import daily_elements
from walkersim.orbit_history.ground_tracks import measured_rates
from walkersim.orbit_history.synchronising import height_beside_m, matching_height_m, shell_in_step
from walkersim.propagation import walker_delta_orbits

DAYS = np.arange(FIRST_DAY, FIRST_DAY + 28)


def rates_of(height_m: float, inclination_deg: float):
    """Return the rates of two satellites flown with SGP4 in the package `sgp4`."""
    orbits = walker_delta_orbits(height_m, inclination_deg, num_planes=2, sats_per_plane=1, phasing=0)
    return measured_rates(daily_elements(fly(orbits, len(DAYS)), DAYS))


def test_ten_degrees_of_inclination_cost_four_hundred_kilometres():
    higher_m = float(matching_height_m(547.44e3, 53.054, 43.054)) - 547.44e3
    assert higher_m == pytest.approx(398e3, abs=1e3)
    planes_apart = rates_of(547.44e3 + higher_m, 43.054).node_deg_per_day - (
        rates_of(547.44e3, 53.054).node_deg_per_day
    )
    assert abs(planes_apart) < 0.02  # J2 alone; the difference without the height is 0.96


def test_satellites_of_another_inclination_go_around_as_fast_at_nearly_the_same_height():
    beside_m = float(height_beside_m(547.44e3, 53.054, 43.054))
    assert 3e3 < beside_m - 547.44e3 < 6e3
    slip = rates_of(beside_m, 43.054).turning_deg_per_day - rates_of(547.44e3, 53.054).turning_deg_per_day
    assert abs(slip) < 0.1  # of 5440 degrees per day


@pytest.mark.parametrize("height_m", [300e3, 547.44e3, 1200e3, 2000e3])
@pytest.mark.parametrize("inclination_deg", [5, 53.054, 75, 90, 98])
def test_the_only_shell_in_step_with_a_shell_is_itself(height_m, inclination_deg):
    """Along the heights at which satellites keep beside those of the shell, planes turn the faster eastward
    the greater the inclination, without exception. So they turn alike at one inclination only."""
    inclinations = np.arange(0, 180.1, 0.25)
    heights = height_beside_m(height_m, inclination_deg, inclinations)
    plane_rate = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + heights, 0, inclinations)
    assert np.diff(plane_rate).min() > 0
    assert shell_in_step(height_m, inclination_deg) == pytest.approx((height_m, inclination_deg), abs=1e-2)


def test_shells_that_meet_again_after_15_and_14_turns():
    first, second = (547.44e3, 53.054), shell_in_step(547.44e3, 53.054, turns_ratio=14 / 15)
    assert second == pytest.approx((876.5e3, 45.0), abs=100)
    one, other = rates_of(*first), rates_of(*second)
    assert other.turning_deg_per_day / one.turning_deg_per_day == pytest.approx(14 / 15, rel=2e-5)
    assert other.node_deg_per_day == pytest.approx(one.node_deg_per_day, abs=0.01)


def test_an_ellipse_for_one_degree_of_inclination_would_hit_the_ground():
    """The rate grows by 1 / (1 - e^2)^2, which makes up for a plane one degree steeper at e = 0.11."""
    axis_m = EARTH_RADIUS_EQUATOR_m + 547.44e3
    eccentricity = np.sqrt(1 - np.sqrt(np.cos(np.radians(54.054)) / np.cos(np.radians(53.054))))
    ellipse, circle = (
        node_drift_deg_per_day(axis_m, *orbit) for orbit in ((eccentricity, 54.054), (0, 53.054))
    )
    assert ellipse == pytest.approx(circle)
    assert axis_m * eccentricity == pytest.approx(750e3, abs=10e3)


def test_no_shell_turns_as_fast_if_it_would_have_to_be_flatter_than_the_equator():
    """A plane near the equator turns fastest of all at its height, and higher up none turns as fast."""
    assert shell_in_step(500e3, 2, turns_ratio=14 / 15) is None
