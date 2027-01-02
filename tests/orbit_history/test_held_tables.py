"""The tables of held tracks, from made-up satellites."""

from tests.orbit_history.test_track_hold import satellite, with_rate
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.held_tables import height_rows, limit_rows, step_rows
from walkersim.orbit_history.held_tracks import MEDIUM
from walkersim.orbit_history.low_shells import _planes_in_year
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.track_hold import HeldCycle

WORKS = Payload("SYSTEM 1", "NOBODY", "+", "2020-01-01")


def test_low_satellites_are_counted_by_height_flown_or_not():
    low = satellite(semi_major_axis_m=EARTH_RADIUS_EQUATOR_m + 500e3, payload=WORKS)
    high = satellite(semi_major_axis_m=EARTH_RADIUS_EQUATOR_m + 900e3)
    drifts = satellite(
        semi_major_axis_m=EARTH_RADIUS_EQUATOR_m + 900e3, cycle=HeldCycle(14, 1, 0.0, 50.0, 0.5)
    )
    below, between, above = height_rows([low, high, drifts, satellite(kind=MEDIUM)])
    assert (below["num_flown"], below["num_flown_and_held"]) == (1, 1)
    assert between["num_payloads"] == 0
    assert (above["num_left_alone"], above["num_left_alone_and_held"]) == (2, 1)


def test_steps_are_counted_for_satellites_on_station_only():
    steps_m = [50.0] * 8 + [300.0, 2000.0]
    members = [
        satellite(kind=MEDIUM, payload=WORKS, largest_step_m=step_m, num_steps=int(step_m > 100))
        for step_m in steps_m
    ]
    on_its_way = satellite(kind=MEDIUM, payload=WORKS, largest_step_m=9e5, axis_spread_m=9e5)
    (row,) = step_rows([*members, on_its_way])
    assert (row["num_sats"], row["num_with_step_over_100_m"], row["num_with_step_over_1_km"]) == (10, 2, 1)
    assert (row["num_steps_over_100_m"], row["largest_step_m"]) == (2, 2000)
    assert step_rows(members[:9]) == []


def test_a_limit_halved_lets_fewer_pass():
    """One satellite that stands still, and one whose track moves by 9 degrees, more than half of 10."""
    still = satellite(payload=WORKS, history=with_rate(1.0))
    moving = satellite(payload=WORKS, history=with_rate(1 + 9 / 360 / 337 / 0.96))
    passed = {row["limits"]: row["num_flown_and_held"] for row in limit_rows([still, moving])}
    assert passed["as stated"] == 2
    assert passed["widest_band_deg x 0.5"] == 1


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
