"""Planes of low shells in step, and with the Sun, on satellites that never flew."""

from dataclasses import fields

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import fly
from tests.orbit_history.test_track_hold import satellite, with_rate
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.held_tracks import SUN_SYNCHRONOUS, track_satellites
from walkersim.orbit_history.low_shells import _planes_in_year, named_shells, plane_pair_rows, plane_rows
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.shells import Shell
from walkersim.orbit_history.synchronising import matching_height_m
from walkersim.orbit_history.track_hold import track_history
from walkersim.orbit_history.with_the_sun import local_time_of_node_h, sun_row

NOBODY = Payload("MADE UP 1", "NOBODY", "+", "2024-01-01")


def test_a_pair_of_heights_that_matches_is_found_alike_and_any_other_is_not():
    first = Shell(547e3, 53.05, 100)
    matching = Shell(float(matching_height_m(547e3, 53.05, 53.22)), 53.22, 100)
    beside = Shell(547e3, 53.22, 100)
    alike, apart = (
        plane_pair_rows([("A", first), ("A", matching)]),
        plane_pair_rows([("A", first), ("A", beside)]),
    )
    assert (alike[0]["planes_alike"], alike[0]["planes_drift_deg_per_day"]) == (
        True,
        pytest.approx(0, abs=1e-4),
    )
    assert apart[0]["planes_alike"] is False
    # Shells of other names are not compared, and two that follow the Sun are left out
    assert plane_pair_rows([("A", first), ("B", matching)]) == []
    assert plane_pair_rows([("A", Shell(560e3, 97.64, 9)), ("A", Shell(700e3, 98.19, 9))]) == []


def test_the_inclination_asked_for_makes_all_planes_turn_alike():
    heights_m = np.repeat([1175e3, 1200e3, 1219e3], 20)
    first = plane_rows("today", heights_m, np.full(60, 87.9), None)
    asked_deg = np.repeat([float(row["inclination_asked_deg"]) for row in first], 20)
    assert asked_deg[0] > 87.9 > asked_deg[-1]
    rates = [row["node_rate_J2_deg_per_day"] for row in plane_rows("today", heights_m, asked_deg, None)]
    assert np.ptp(rates) < 2e-5
    assert np.ptp([row["node_rate_J2_deg_per_day"] for row in first]) > 0.003


def test_a_plane_is_compared_with_the_one_beside_it_in_space():
    """Three planes at nodes of 10, 40 and 25 degrees: the lowest and the highest are beside each other."""
    heights_m = np.repeat([1175e3, 1200e3, 1219e3], 20)
    nodes_deg = np.repeat([10.0, 40.0, 25.0], 20)
    lowest, middle, highest = plane_rows("today", heights_m, np.full(60, 87.9), None, nodes_deg)
    assert [row["next_plane_east_deg"] for row in (lowest, highest, middle)] == [15, 15, 330]
    assert [row["above_next_plane_east_km"] for row in (lowest, highest)] == [-44, 19]
    # A turn takes longer by 3/2 of the share of height, on 13.2 turns a day
    ahead_deg_per_day = lowest["satellites_run_ahead_of_next_plane_east_deg_per_day"]
    assert ahead_deg_per_day == pytest.approx(360 * 13.2 * 1.5 * 44 / (6378 + 1197), rel=0.02)


def test_a_shell_has_one_in_a_hundred_of_its_name():
    def shell(height_m: float, num_sats: int) -> ElementSets:
        orbits = [
            CircularOrbit(EARTH_RADIUS_EQUATOR_m + height_m, np.radians(53), 0.0, 0.01 * k)
            for k in range(num_sats)
        ]
        sets = fly(orbits, 0)
        return sets.select(np.append(np.diff(sets.satellite) != 0, True))

    large, small = shell(550e3, 590), shell(600e3, 10)
    together = ElementSets(
        np.arange(600),
        *(
            np.concatenate([getattr(large, field.name), getattr(small, field.name)])
            for field in fields(ElementSets)[1:]
        ),
    )

    def sizes(name: str, **limits) -> list[int]:
        payloads = {k: Payload(f"{name} {k}", "NOBODY", "+", "2024-01-01") for k in range(600)}
        return sorted(len(members) for _, _, members in named_shells(together, payloads, **limits))

    assert sizes("MADE UP") == [10, 590]
    assert sizes("MADE UP", least_share=0.02) == [590]
    assert sizes("COSMOS") == []


def test_the_local_time_stands_still_for_the_inclination_that_follows_the_sun():
    def orbit(inclination_deg: float) -> CircularOrbit:
        return CircularOrbit(EARTH_RADIUS_EQUATOR_m + 700e3, np.radians(inclination_deg), 1.0, 0.5)

    # By J2 it is 98.19 degrees, and SGP4, with the terms after J2, asks for a little more
    sets = fly([orbit(98.23), orbit(98.29)], 200)
    followed, drifting = track_satellites(sets, {0: NOBODY, 1: NOBODY})
    assert followed.kind == drifting.kind == SUN_SYNCHRONOUS
    row, other = sun_row(followed), sun_row(drifting)
    assert (row["kept"], other["kept"]) == (True, False)
    # 0.06 degrees of inclination turn a plane by 0.0072 degrees a day. From the middle of the first ten sets
    # to that of the last ten are 191 days: 1.38 degrees, or 5.5 minutes
    assert other["moved_min"] - row["moved_min"] == pytest.approx(5.5, abs=0.2)


def test_the_local_time_of_a_node_counts_from_the_mean_sun():
    """Its longitude is 280.460 + 0.9856474 d degrees, d days after noon of 1 January 2000 (Astronomical
    Almanac). The node is at the axis, 0 degrees, at the start."""
    orbit = CircularOrbit(EARTH_RADIUS_EQUATOR_m + 700e3, np.radians(98.19), 0.0, 0.0)
    sets = fly([orbit], 2)
    sun_deg = 280.460 + 0.9856474 * (sets.day - 10957.5)
    expected_h = (12 + (sets.node_deg - sun_deg) / 15) % 24
    np.testing.assert_allclose(local_time_of_node_h(track_history(sets)), expected_h, atol=0.01)


def test_the_planes_of_the_year_have_their_measured_rate():
    """15 satellites whose nodes stand still: the Earth turns under them once in a sidereal day."""
    sidereal_days = with_rate(13.0).day * 360 / 360.98564736629
    history = with_rate(13.0)
    history = type(history)(sidereal_days, history.turned_deg, history.earth_turned_deg)
    planes = [
        satellite(
            payload=Payload(f"ONEWEB-{k}", "UK", "+", "2020-01-01"),
            semi_major_axis_m=EARTH_RADIUS_EQUATOR_m + 1200e3,
            inclination_deg=87.9,
            history=history,
        )
        for k in range(15)
    ]
    (row,) = _planes_in_year(planes)
    assert (row["num_sats"], row["node_rate_measured_deg_per_day"]) == (15, 0)
    assert row["node_rate_J2_deg_per_day"] < -0.19
