"""Shells, planes and places: the measures give back what was put into made-up shells."""

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.daily import daily_elements
from walkersim.orbit_history.ground_tracks import measured_rates
from walkersim.orbit_history.in_step import common_motion_deg, moved_deg, moved_since_deg, places_deg
from walkersim.orbit_history.shells import (
    NO_PLANE,
    Shell,
    distances_between_planes_deg,
    find_shells,
    on_station,
    plane_nodes_deg,
    planes_from_nodes,
)
from walkersim.orbit_history.synchronising import slip_deg_per_day
from walkersim.orbit_history.year_shells import stationed_shells
from walkersim.propagation import walker_delta_orbits

NUM_DAYS = 60
DAYS = np.arange(FIRST_DAY, FIRST_DAY + NUM_DAYS)
SHELL = Shell(547e3, 53.05, 40)


def walker(height_km: float = 547.0, inclination_deg: float = 53.05) -> list[CircularOrbit]:
    return walker_delta_orbits(height_km * 1e3, inclination_deg, num_planes=8, sats_per_plane=5, phasing=3)


def raised(orbit: CircularOrbit, by_m: float) -> CircularOrbit:
    return CircularOrbit(
        orbit.radius_m + by_m,
        orbit.inclination_rad,
        orbit.ascending_node_rad,
        orbit.argument_of_latitude_rad,
    )


def test_two_shells_are_found_and_a_satellite_on_its_way_is_not_counted():
    orbits = walker() + walker(540.0, 53.22)[:30] + walker(400.0)[:1]
    daily = daily_elements(fly(orbits, 1), DAYS[:1])
    first, second = find_shells(daily.orbit_height_m[0], daily.inclination_deg[0], least_sats=10)
    assert (first.num_sats, second.num_sats) == (40, 30)
    assert [first.orbit_height_m, second.orbit_height_m] == pytest.approx([547e3, 540e3], abs=1)
    assert [first.inclination_deg, second.inclination_deg] == pytest.approx([53.05, 53.22])


def test_a_satellite_that_leaves_is_off_station_from_a_week_before():
    daily = daily_elements(fly(walker(), NUM_DAYS), DAYS)
    daily.orbit_height_m[30:, 7] -= 5e3
    station = on_station(daily, SHELL)
    assert station[:, :7].all()
    assert station[:23, 7].all()
    assert not station[23:, 7].any()


def test_planes_are_found_across_the_zero_of_the_angle():
    nodes = np.array([359.9, 0.1, 0.0, 90.1, 89.9, 90.0, 270.0, 270.1, 270.05, 200.0, np.nan])
    planes = planes_from_nodes(nodes)
    assert planes.tolist() == [0, 0, 0, 1, 1, 1, 2, 2, 2, NO_PLANE, NO_PLANE]
    assert plane_nodes_deg(nodes, planes) == pytest.approx([0, 90, 270.05], abs=1e-9)
    assert distances_between_planes_deg(np.array([0, 90, 270.05])) == pytest.approx([90, 180.05, 89.95])


def test_planes_of_a_shell_keep_their_distance_and_another_inclination_drifts_as_J2_predicts():
    """SGP4 has terms beyond the formula, J2 squared and J4. Here they are 0.35 % of the difference."""
    first, second = (daily_elements(fly(walker(547.0, i), NUM_DAYS), DAYS) for i in (53.05, 70.0))
    assert np.abs(moved_since_deg(places_deg(first.node_deg), 0)).max() < 1e-3

    drift_apart = common_motion_deg(second.node_deg) - common_motion_deg(first.node_deg)
    axis_m = EARTH_RADIUS_EQUATOR_m + 547e3
    predicted = node_drift_deg_per_day(axis_m, 0, 70.0) - node_drift_deg_per_day(axis_m, 0, 53.05)
    assert drift_apart[-1] / (NUM_DAYS - 1) == pytest.approx(float(predicted), rel=5e-3)


def test_a_satellite_at_another_height_slips_by_whole_turns():
    """1 km higher is 1.2 degrees a day behind, 10 km is more than a turn in 60 days."""
    orbits = walker()
    orbits[3] = raised(orbits[3], 1e3)
    orbits[4] = raised(orbits[4], 10e3)
    daily = daily_elements(fly(orbits, NUM_DAYS), DAYS)
    moved = moved_since_deg(places_deg(daily.argument_of_latitude_deg), 0)[-1]
    for satellite, higher_m in ((3, 1e3), (4, 10e3)):
        slip = slip_deg_per_day(547e3, 547e3 + higher_m, 53.05) * (NUM_DAYS - 1)
        assert moved[satellite] == pytest.approx(slip, rel=2e-3)
    assert moved[4] < -360
    assert np.abs(np.delete(moved, [3, 4])).max() < 0.05


def test_common_drag_keeps_the_pattern_and_different_drag_breaks_it():
    """The point of the whole question: the same loss for all changes nothing between them."""
    drag = np.full(40, 3e-4)
    alike = daily_elements(fly(walker(), NUM_DAYS, drag), DAYS)
    drag[5] *= 1.1
    unlike = daily_elements(fly(walker(), NUM_DAYS, drag), DAYS)
    lost_m = alike.orbit_height_m[0] - alike.orbit_height_m[-1]
    assert lost_m.min() > 1e3
    assert np.abs(moved_since_deg(places_deg(alike.argument_of_latitude_deg), 0)).max() < 0.05
    moved = moved_since_deg(places_deg(unlike.argument_of_latitude_deg), 0)[-1]
    assert moved[5] > 1
    assert np.abs(np.delete(moved, 5)).max() < 0.05


def test_a_missing_satellite_and_missing_days_change_nothing_for_the_others():
    daily = daily_elements(fly(walker(), NUM_DAYS), DAYS)
    argument_deg = daily.argument_of_latitude_deg
    argument_deg[:, 11] = np.nan
    argument_deg[20:25, 12] = np.nan
    moved = moved_deg(places_deg(argument_deg), 30)
    assert np.isnan(moved[:, 11]).all()
    assert np.nanmax(np.abs(moved)) < 0.05


def test_a_day_without_any_satellite_does_not_spoil_the_days_after():
    daily = daily_elements(fly(walker(), NUM_DAYS), DAYS)
    whole = common_motion_deg(daily.node_deg)
    daily.node_deg[20:22] = np.nan
    common = common_motion_deg(daily.node_deg)
    assert np.isnan(common[20:22]).all()
    assert np.delete(common, [20, 21]) == pytest.approx(np.delete(whole, [20, 21]), abs=1e-3)

    complete = measured_rates(daily)
    daily.argument_of_latitude_deg[20:22] = np.nan
    assert measured_rates(daily).turning_deg_per_day == pytest.approx(complete.turning_deg_per_day, abs=1e-3)
    assert measured_rates(daily).node_deg_per_day == pytest.approx(complete.node_deg_per_day, abs=1e-4)


def test_a_plane_that_runs_ahead_is_found_and_the_others_keep_their_phasing():
    """Plane 2 flies 100 m lower, which makes it run ahead by 0.12 degrees a day. Of plane 5 three satellites
    of five leave, and then nothing is said about it."""
    orbits = walker()
    orbits[10:15] = [raised(orbit, -100) for orbit in orbits[10:15]]
    daily = daily_elements(fly(orbits, NUM_DAYS), DAYS)
    daily.orbit_height_m[40:, 25:28] += 5e3
    (shell,) = stationed_shells("MADE UP", daily, first_day=1, least_sats=30)
    fast, thinned = shell.plane[10], shell.plane[25]
    ahead = shell.planes_ahead_deg()
    assert ahead[-1, fast] == pytest.approx(slip_deg_per_day(547e3, 547e3 - 100, 53.05) * 58, rel=0.02)
    assert np.isnan(ahead[-1, thinned])
    assert np.nanmax(np.abs(np.delete(ahead, fast, axis=1))) < 0.05
    grown = shell.planes_ahead_from_first_to_last_month_deg()
    assert np.nanargmax(np.abs(grown)) == fast
    # Plane 2 has left its place, and the three are not there any more.
    assert shell.num_in_place_on_last_day() == 40 - 5 - 3


def test_a_plane_does_not_move_when_some_of_its_satellites_leave():
    """Three satellites of a plane stand 0.3 degrees beside the other two, and leave halfway."""
    orbits = [
        CircularOrbit(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + np.radians(0.3 if number in (0, 1, 2) else 0),
            orbit.argument_of_latitude_rad,
        )
        for number, orbit in enumerate(walker())
    ]
    daily = daily_elements(fly(orbits, NUM_DAYS), DAYS)
    daily.orbit_height_m[30:, :3] += 5e3
    (shell,) = stationed_shells("MADE UP", daily, first_day=1, least_sats=30)
    assert shell.num_on_station[1] == 40
    assert shell.num_on_station[-1] == 37
    assert np.nanmax(np.abs(shell.plane_distance_change_deg())) < 1e-3
