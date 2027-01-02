"""What the numbers of an element set mean, against the `sgp4` package, and bringing them to midnight."""

from datetime import UTC, datetime

import numpy as np
import pytest
from sgp4.api import WGS72, Satrec

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.daily import daily_elements, latest_elements, wrapped_deg
from walkersim.orbit_history.element_sets import (
    date_text,
    day_number,
    largest_node_shift_by_axes_deg,
    mean_semi_major_axis_m,
    published_mean_motion_turns_per_day,
    read_celestrak_csv,
)
from walkersim.orbit_history.space_track_series import read_series
from walkersim.propagation import walker_delta_orbits

# Vallado's first example: Vanguard 1, an element set from the year 2000 that SGP4 is tested with.
VANGUARD = [
    "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753",
    "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667",
]
VANGUARD_AS_CSV = (
    "OBJECT_NAME,OBJECT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION,RA_OF_ASC_NODE,ARG_OF_PERICENTER,"
    "MEAN_ANOMALY,NORAD_CAT_ID\n"
    "VANGUARD 1,1958-002B,2000-06-27T18:50:19.733568,10.82419157,.1859667,34.2682,348.7242,331.7664,19.3264,"
    "{number}\n"
)


def vanguard(tmp_path, number: int = 5):
    path = tmp_path / "today_vanguard.csv"
    path.write_text(VANGUARD_AS_CSV.format(number=number))
    return read_celestrak_csv(path)


def test_the_mean_height_is_the_one_sgp4_uses(tmp_path):
    record = Satrec.twoline2rv(*VANGUARD, WGS72)
    sets = vanguard(tmp_path)
    assert sets.semi_major_axis_m()[0] == pytest.approx(record.a * 6_378_135.0, abs=0.01)


@pytest.mark.parametrize(("height_km", "inclination_deg"), [(547, 53.05), (1200, 87.9), (560, 97.6)])
def test_height_and_published_mean_motion_are_each_others_reverse(height_km, inclination_deg):
    axis_m = EARTH_RADIUS_EQUATOR_m + height_km * 1e3
    turns = published_mean_motion_turns_per_day(axis_m, 0.001, inclination_deg)
    assert mean_semi_major_axis_m(turns, 0.001, inclination_deg) == pytest.approx(axis_m, abs=0.1)


def test_a_file_from_celestrak_gives_its_numbers(tmp_path):
    sets = vanguard(tmp_path)
    moment = (datetime(2000, 6, 27, tzinfo=UTC) - datetime(1970, 1, 1, tzinfo=UTC)).days + 0.78495062
    assert sets.satellite.tolist() == [5]
    assert sets.day[0] == pytest.approx(moment, abs=1e-9)
    assert sets.eccentricity[0] == 0.1859667
    assert sets.argument_of_latitude_deg()[0] == pytest.approx((331.7664 + 19.3264) % 360)


def test_a_catalogue_number_can_have_six_digits(tmp_path):
    """The two-line format has no room for them: 873 satellites of the six constellations were missing."""
    assert vanguard(tmp_path, number=101819).satellite.tolist() == [101819]


@pytest.mark.parametrize(("height_km", "inclination_deg"), [(540, 53.217), (490, 43), (774.6, 86.4)])
def test_the_moving_equator_shifts_nodes_by_no_more_than_the_limit(height_km, inclination_deg):
    """Planes that turn about an axis which itself tilts, step by step, against the formula."""
    axis_m = EARTH_RADIUS_EQUATOR_m + height_km * 1e3
    turn = np.radians(node_drift_deg_per_day(axis_m, 0, inclination_deg))
    tilt_per_day = np.radians(20.04 / 3600) / 365.25
    node, inclination = np.radians(np.arange(0, 360, 5.0)), np.radians(inclination_deg)
    normal = np.stack(
        [
            np.sin(inclination) * np.sin(node),
            -np.sin(inclination) * np.cos(node),
            np.full(len(node), np.cos(inclination)),
        ],
        axis=-1,
    )
    largest_deg = 0.0
    for day in range(332):
        angle = tilt_per_day * day
        pole, x = np.array([np.sin(angle), 0, np.cos(angle)]), np.array([np.cos(angle), 0, -np.sin(angle)])
        seen_deg = np.degrees(np.arctan2(normal @ x, -normal[:, 1]))
        moved_deg = wrapped_deg(seen_deg - np.degrees(node) - np.degrees(turn) * day)
        largest_deg = max(largest_deg, np.ptp(moved_deg))
        # Rotation by one day's turn about the pole of that day (Rodrigues).
        normal = (
            normal * np.cos(turn)
            + np.cross(pole, normal) * np.sin(turn)
            + np.outer(normal @ pole, pole) * (1 - np.cos(turn))
        )
    limit_deg = largest_node_shift_by_axes_deg(height_km * 1e3, inclination_deg)
    assert 0.8 * limit_deg < largest_deg < 1.02 * limit_deg < 0.001


def test_days_are_counted_from_1970():
    assert day_number("1970-01-02") == 1
    assert date_text(day_number("2024-05-11")) == "2024-05-11"


def test_the_public_series_is_read_without_predictions_and_repeated_sets(tmp_path):
    """Angles are in radians there, and the mean motion in radians per minute; two kinds of files exist."""
    header = (
        "Satellite_Number,Satellite_Name,Timestamp,Mean_Anomaly,Right_Ascension_of_Node,Argument_of_Perigee,"
        "Eccentricity,Inclination,Mean_Motion\n"
    )
    numbers = f"{np.pi / 2},{np.pi},{np.pi / 4},0.001,{np.radians(53)},{15 * 2 * np.pi / 1440}\n"
    (tmp_path / "full_2024-05-10_2024-05-11_space_track_data.csv").write_text(
        header
        + f"7,STARLINK-7,2024-05-10 12:00:00.000,{numbers}"
        + f"7,STARLINK-7,2024-05-14 12:00:00.000,{numbers}"  # a prediction
        + f"8,FENGYUN 1C DEB,2024-05-10 12:00:00.000,{numbers}"
    )
    (tmp_path / "over_2024-05-11_2024-05-12_space_track_data.csv").write_text(
        header.replace("Timestamp", "Epoch") + f"7,STARLINK-7,2024-05-10 12:00:00.000,{numbers}"
    )
    sets, names = read_series(tmp_path, ["STARLINK"])
    assert names == {7: "STARLINK-7"}
    assert len(sets) == 1
    assert sets.day[0] == day_number("2024-05-10") + 0.5
    found = [sets.mean_motion_turns_per_day[0], sets.inclination_deg[0], sets.node_deg[0]]
    assert found == pytest.approx([15, 53, 180])
    assert sets.argument_of_latitude_deg()[0] == pytest.approx(135)


def test_satellites_are_brought_to_midnight():
    """Sets at random times of day, with drag, against sets that hold at midnight."""
    orbits = walker_delta_orbits(547e3, 53.05, num_planes=3, sats_per_plane=4, phasing=1)
    days = np.arange(FIRST_DAY, FIRST_DAY + 20)
    daily = daily_elements(fly(orbits, 20, drag_terms=3e-4), days)
    often = daily_elements(fly(orbits, 20, drag_terms=3e-4, sets_per_day=50), days)
    assert np.abs(daily.orbit_height_m - often.orbit_height_m).max() < 1
    assert np.abs(wrapped_deg(daily.node_deg - often.node_deg)).max() < 1e-3
    assert np.abs(wrapped_deg(daily.argument_of_latitude_deg - often.argument_of_latitude_deg)).max() < 0.03


def test_nothing_is_said_across_a_long_gap():
    sets = fly(walker_delta_orbits(547e3, 53, 1, 1, 0), 20)
    # The last set before is from day 4, the next one from day 12, both after midnight.
    is_away = (sets.day > FIRST_DAY + 5) & (sets.day < FIRST_DAY + 12)
    days = np.arange(FIRST_DAY, FIRST_DAY + 20)
    daily = daily_elements(sets.select(~is_away), days)
    assert np.flatnonzero(np.isnan(daily.node_deg[:, 0])).tolist() == list(range(5, 13))


def test_todays_elements_are_carried_to_one_moment():
    orbits = walker_delta_orbits(547e3, 53.05, num_planes=3, sats_per_plane=4, phasing=1)
    sets = fly(orbits, 1)
    latest = latest_elements(sets.select(sets.day < FIRST_DAY + 1), FIRST_DAY + 1.0)
    daily = daily_elements(sets, np.array([FIRST_DAY + 1]))
    assert np.abs(wrapped_deg(latest.node_deg - daily.node_deg)).max() < 0.01
    assert np.abs(wrapped_deg(latest.argument_of_latitude_deg - daily.argument_of_latitude_deg)).max() < 0.05
