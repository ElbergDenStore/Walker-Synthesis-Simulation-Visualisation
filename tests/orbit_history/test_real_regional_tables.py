"""The tables in data/real_regional/, and what docs/real_regional_constellations.md concludes from them; and
the way from downloaded files to tables, with satellites that never flew."""

import csv
from pathlib import Path

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import fly
from tests.orbit_history.test_tables import write_series, write_today
from walkersim.config import SmallestSearchConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.element_sets import read_celestrak_csv
from walkersim.orbit_history.held_tables import write_held
from walkersim.orbit_history.held_tracks import track_satellites
from walkersim.orbit_history.payloads import read_payload_series, read_payloads
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit
from walkersim.orbit_history.same_track import write_same_track
from walkersim.orbit_history.walker_beside import BANDS, WALKER_HEIGHT_km
from walkersim.orbit_history.with_the_sun import write_with_the_sun
from walkersim.synthesis.smallest.command import find_smallest

TABLES = Path(__file__).parents[2] / "data/real_regional"


def rows(name: str) -> list[dict[str, str]]:
    return read_rows(TABLES / f"{name}.csv")


def column(table: list[dict[str, str]], name: str) -> np.ndarray:
    return np.array([float(row[name]) for row in table])


def service(system: str, min_elevation_deg: float) -> dict[str, str]:
    (row,) = (
        row
        for row in rows("service")
        if row["system"] == system and float(row["min_elevation_deg"]) == min_elevation_deg
    )
    return row


def test_few_low_satellites_hold_a_track_and_none_of_a_large_constellation():
    counts = {row["kind"]: row for row in rows("held_counts")}
    low = [counts[kind] for kind in ("low, Sun-synchronous", "low, other")]
    assert sum(int(row["num_flown"]) for row in low) == 8401
    assert sum(int(row["num_flown_and_held"]) for row in low) == 57
    names = " ".join(row["name"] for row in rows("held_satellites") if row["kind"].startswith("low"))
    for constellation in ("STARLINK", "ONEWEB", "IRIDIUM", "GLOBALSTAR M07", "FLOCK", "LEMUR"):
        assert constellation not in names


def test_the_control_is_passed_by_less_than_one_in_a_hundred_where_it_can_be():
    lower, middle, upper = rows("held_by_height")
    assert lower["num_left_alone_and_held"] == middle["num_left_alone_and_held"] == "0"
    assert (upper["num_left_alone"], upper["num_left_alone_and_held"]) == ("1025", "7")


def test_what_each_limit_decides():
    limits = {row["limits"]: row for row in rows("held_limits")}
    one_changed = [int(row["num_flown_and_held"]) for name, row in limits.items() if " and " not in name]
    assert (min(one_changed), max(one_changed)) == (41, 65)
    both = limits["share_of_pass x 2 and most_chance x 3"]
    assert (both["most_common_name"], both["num_of_that_name"]) == ("STARLINK", "115")
    assert float(both["median_band_of_that_name_deg"]) == pytest.approx(9.15, abs=0.01)


def test_glonass_lies_within_a_quarter_of_the_distance_between_passes():
    medium = [row for row in rows("held_systems") if row["kind"].startswith("medium")]
    share = {(row["name"], row["state"]): float(row["tracks_within_share"]) for row in medium}
    assert share[("GLONASS", "left alone")] == 0.95
    assert min(share[(name, "working")] for name in ("NAVSTAR", "BEIDOU", "GSAT")) == 0.87

    held = [row for row in rows("held_satellites") if "[GLONASS" in row["name"] and row["state"] == "working"]
    operational = column([row for row in held if row["status_2027"] == "+"], "track_longitude_deg")
    backups = column([row for row in held if row["status_2027"] == "B"], "track_longitude_deg")
    assert (len(operational), np.ptp(operational)) == (21, pytest.approx(5.62, abs=0.01))
    np.testing.assert_allclose(np.sort(backups), [4.9, 9.4, 12.2, 16.9], atol=0.05)


def test_gps_is_pushed_hardest_and_the_others_by_less_than_a_kilometre():
    steps = {row["name"]: row for row in rows("navigation_steps")}
    over_1_km = {name: (row["num_with_step_over_1_km"], row["num_sats"]) for name, row in steps.items()}
    assert over_1_km == {
        "BEIDOU": ("0", "26"),
        "GLONASS": ("0", "25"),
        "GSAT": ("0", "25"),
        "NAVSTAR": ("23", "36"),
    }
    small = {name: row["num_with_step_over_100_m"] for name, row in steps.items() if name != "NAVSTAR"}
    assert small == {"BEIDOU": "6", "GLONASS": "4", "GSAT": "1"}
    assert int(steps["BEIDOU"]["largest_step_m"]) == 456


@pytest.mark.parametrize(
    ("system", "elevation", "num_sats", "south_deg"),
    [("ASBM", 10, 2, 55), ("ASBM", 20, 2, 65), ("Arktika-M", 20, 2, 70), ("Meridian", 20, 5, 40)],
)
def test_few_satellites_on_ellipses_serve_the_cap_around_the_pole(system, elevation, num_sats, south_deg):
    row = service(system, elevation)
    assert int(row["num_sats"]) == num_sats
    assert (float(row["all_around_south_deg"]), float(row["all_around_north_deg"])) == (south_deg, 90)


def test_the_longitudes_differ_as_the_number_of_turns_says():
    """One, two or three favoured longitudes; near the pole they merge, and with many turns there are none."""
    ratio = {
        (row["system"], int(row["latitude_deg"])): float(row["fewest_over_most"])
        for row in rows("service_by_latitude")
    }
    for system in ("Michibiki", "NavIC, four at once", "BeiDou, 24 hours only, four at once"):
        assert ratio[(system, 0)] == ratio[(system, 40)] == 0
    for system in ("Arktika-M", "Meridian", "EKS", "Shiyan-10 and TJS"):
        assert ratio[(system, 0)] == 0
        assert ratio[(system, 0)] < ratio[(system, 20)] < ratio[(system, 40)] < ratio[(system, 60)] < 1
        assert ratio[(system, 70)] > 0.95
    assert ratio[("ASBM", 0)] == 0.49
    for system in ("GPS", "GLONASS", "Galileo", "BeiDou, medium only"):
        assert min(value for (name, _), value in ratio.items() if name == f"{system}, four at once") > 0.9


def test_satellites_of_two_countries_share_one_track():
    train = [row for row in rows("same_track") if row["turns"] == "237"]
    assert len(train) == 7
    assert {row["owner"] for row in train} == {"ARGN", "IT"}
    assert np.abs(column(train, "beside_first_km")).max() < 2
    behind = column(train, "days_behind_first")
    np.testing.assert_allclose(behind, np.round(behind), atol=0.01)


def test_the_planes_of_oneweb_turn_alike_because_the_lower_ones_are_steeper():
    for period, apart_deg_per_day, off_deg in (("today", 0.00093, 0.006), ("year", 0.00155, 0.0096)):
        planes = [row for row in rows("planes_by_height") if row["period"] == period]
        assert len(planes) == 12
        name = "node_rate_J2_deg_per_day" if period == "today" else "node_rate_measured_deg_per_day"
        assert np.ptp(column(planes, name)) == pytest.approx(apart_deg_per_day, abs=1e-5)
        off = column(planes, "inclination_deg") - column(planes, "inclination_asked_deg")
        assert np.abs(off).max() < off_deg
        slip = column(planes, "satellites_run_ahead_of_plane_below_deg_per_day")[1:]
        assert (slip.min(), slip.max()) == pytest.approx((-3.79, -3.67), abs=0.025)
    planes_km = column(planes, "orbit_height_km")
    at_one_inclination = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + planes_km * 1000, 0, 87.905)
    assert np.ptp(at_one_inclination) == pytest.approx(0.0041, abs=0.0001)


def test_which_low_shells_turn_alike_today():
    pairs = [row for row in rows("planes_in_step") if row["planes_alike"] == "True"]
    apart = [row for row in pairs if float(row["inclination_apart_deg"]) > 0.01]
    assert {row["name"] for row in apart} == {"ONEWEB", "IRIDIUM", "QIANFAN"}
    starlink = [row for row in rows("planes_in_step") if row["name"] == "STARLINK"]
    large = [row for row in starlink if min(int(row["num_first"]), int(row["num_second"])) > 800]
    assert np.abs(column(large, "planes_drift_deg_per_day")).min() > 0.9


def test_one_low_shell_below_50_degrees_keeps_its_longitudes_unlike():
    """That of Yaogan-50, whose track repeats every day. In all others the difference goes with the days."""
    bands = rows("low_bands")
    assert len(bands) == 17
    for name in ("fewest_over_most_at_equator", "fewest_over_most_at_edge"):
        unlike = [(row["name"], row["shell"]) for row in bands if float(row[name]) < 0.975]
        assert unlike == [("YAOGAN", "955.0 km, 142°")]


def test_five_yaogan_50_in_five_planes_share_one_daily_track():
    found = rows("common_tracks")
    assert {(row["group"], row["num_planes"]) for row in found} == {
        ("KORSAT", "3"),
        ("TIANPING", "1"),
        ("YAOGAN", "5"),
    }
    yaogan = [row for row in found if row["group"] == "YAOGAN"]
    assert {(row["turns"], row["days"]) for row in yaogan} == {("14", "1")}
    assert np.ptp(column(yaogan, "crossing_deg")) < 0.03
    assert column(yaogan, "moved_deg").max() < 0.03


def test_korsat_3_flies_below_the_three_that_share_a_track():
    height_km = {row["name"]: float(row["orbit_height_km"]) for row in rows("members_today")}
    on_track = [height_km[f"KORSAT-{number}"] for number in (1, 2, 4)]
    assert np.ptp(on_track) < 0.2
    assert np.mean(on_track) - height_km["KORSAT-3"] == pytest.approx(3.4, abs=0.1)


def test_the_daily_track_favours_longitudes_more_the_higher_a_satellite_must_stand():
    seen = [row for row in rows("common_tracks_seen") if row["group"] == "YAOGAN"]
    worst = {}
    for elevation in ("10.0", "20.0", "40.0"):
        ratios = []
        for latitude in np.arange(0, 40.1, 2.5):
            minutes = [
                float(row["minutes_per_day"])
                for row in seen
                if row["min_elevation_deg"] == elevation and float(row["latitude_deg"]) == latitude
            ]
            ratios.append(min(minutes) / max(minutes))
        worst[elevation] = round(min(ratios), 2)
    assert worst == {"10.0": 0.85, "20.0": 0.83, "40.0": 0.64}


def test_planes_of_oneweb_beside_each_other_slip_fast():
    """Except across the seam of the star, where the next plane east is half a turn away."""
    planes = [row for row in rows("planes_by_height") if row["period"] == "today"]
    beside = [row for row in planes if float(row["next_plane_east_deg"]) < 20]
    slip = np.abs(column(beside, "satellites_run_ahead_of_next_plane_east_deg_per_day"))
    assert (len(beside), np.sum(slip > 18)) == (11, 10)
    assert (slip.min(), slip[slip > 18].min(), slip.max()) == pytest.approx((3.67, 18.72, 22.57), abs=0.03)


def test_all_ellipses_of_12_and_16_hours_are_near_the_critical_inclination():
    """Those within 2 % of 1.5 or 2 turns a day. AO-10, at 2.05 turns and 26 degrees, is not among them."""
    ellipses = rows("ellipses_today")
    turns = column(ellipses, "turns_per_day")
    shown = [
        row
        for row, rate in zip(ellipses, turns, strict=True)
        if min(abs(rate / 1.5 - 1), abs(rate / 2 - 1)) < 0.02
    ]
    assert len(shown) == 20
    inclination_deg = column(shown, "inclination_deg")
    assert (inclination_deg.min(), inclination_deg.max()) == (62.7, 65.5)
    # Just outside, within 5 %, are five; the three unnamed ones were launched in 2026
    near = [
        row["name"]
        for row, rate in zip(ellipses, turns, strict=True)
        if 0.02 <= min(abs(rate / 1.5 - 1), abs(rate / 2 - 1)) < 0.05
    ]
    assert len(near) == 5, near


def test_positions_hold_for_a_day_to_some_kilometres():
    checks = rows("position_checks")
    after_a_day = {
        row["name"]: float(row["distance_km_median"]) for row in checks if row["after_days"] == "1.0"
    }
    far = {name for name, distance_km in after_a_day.items() if distance_km > 1.5}
    assert far == {"XMM-NEWTON"}
    assert after_a_day["XMM-NEWTON"] < 10


def test_distances_are_compared_with_their_like():
    asbm = rows("beside_walker")[0]
    assert (float(asbm["delay_ms_middle"]), float(asbm["walker_delay_ms_middle"])) == (143.2, 5.0)
    assert (float(asbm["more_loss_dB_middle"]), float(asbm["more_loss_dB_farthest"])) == (29.2, 26.8)


def test_every_band_beside_a_walker_constellation_is_served_by_its_system():
    places = rows("service_map")
    for band in BANDS:
        lowest = [
            float(row["lowest_elevation_deg"])
            for row in places
            if row["system"] == band.system
            and band.south_deg <= float(row["latitude_deg"]) <= band.north_deg
            and band.west_deg <= float(row["longitude_deg"]) <= band.east_deg
        ]
        # The grid has places every 5 degrees
        assert min(lowest) >= band.min_elevation_deg - 0.5, band.system


def test_the_walker_constellation_for_the_arctic_is_what_the_search_proves(tmp_path):
    """Those for the other bands were found in the same way; they take longer."""
    arctic = BANDS[0]
    config = SmallestSearchConfig(
        kind="both",
        orbit_heights_km=(WALKER_HEIGHT_km,),
        latitude_range_deg=(arctic.south_deg, arctic.north_deg),
        min_elevation_deg=arctic.min_elevation_deg,
    )
    search = find_smallest(config, tmp_path)
    assert search.is_finished
    assert search.smallest.num_sats == arctic.smallest.num_sats


def test_from_downloaded_files_to_tables(tmp_path):
    """Two satellites on one track, the second a quarter of a turn of the Earth behind, one that drifts, one
    dead, and a piece of debris on the same track."""
    wanted = RepeatingOrbit(43, 3, 66.0)
    behind_days = 0.25
    turned_rad = 2 * np.pi * behind_days * 43 / 3
    radius_m = EARTH_RADIUS_EQUATOR_m + wanted.orbit_height_m
    inclination = np.radians(66)
    first = CircularOrbit(radius_m, inclination, 1.0, 0.5)
    second = CircularOrbit(radius_m, inclination, 1.0 + 2 * np.pi * behind_days, 0.5 - turned_rad)
    drifting = CircularOrbit(radius_m + 3000, inclination, 2.0, 0.5)
    sets = fly([first, second, drifting, first, first], 200)
    names = ["PAIR 1", "PAIR 2", "LOOSE 1", "OLD 1", "OLD DEB"]
    write_series(tmp_path / "series", sets, names)
    with (tmp_path / "satcat.csv").open("w", newline="") as file:
        table = csv.writer(file)
        table.writerow(
            ["OBJECT_NAME", "NORAD_CAT_ID", "OBJECT_TYPE", "OPS_STATUS_CODE", "OWNER", "LAUNCH_DATE"]
        )
        for number, (name, kind, status) in enumerate(
            zip(names, ("PAY", "PAY", "PAY", "PAY", "DEB"), ("+", "+", "+", "-", ""), strict=True)
        ):
            table.writerow([name, number, kind, status, "NOBODY", f"202{number}-01-01"])

    payloads = read_payloads(tmp_path / "satcat.csv")
    assert set(payloads) == {0, 1, 2, 3}
    satellites = track_satellites(read_payload_series(tmp_path / "series", payloads), payloads)
    write_today(tmp_path / "active.csv", sets)
    today = read_celestrak_csv(tmp_path / "active.csv").in_order()
    write_held(satellites, tmp_path)
    write_same_track(satellites, today, payloads, tmp_path)
    write_with_the_sun(satellites, tmp_path)

    held = read_rows(tmp_path / "held_satellites.csv")
    assert {(row["name"], row["state"]) for row in held} == {
        ("PAIR 1", "working"),
        ("PAIR 2", "working"),
        ("OLD 1", "left alone"),
    }
    (one, other) = read_rows(tmp_path / "same_track.csv")
    assert (one["name"], other["name"]) == ("PAIR 1", "PAIR 2")
    assert float(other["days_behind_first"]) == pytest.approx(behind_days, abs=0.002)
    assert read_rows(tmp_path / "sun_synchronous.csv") == []
