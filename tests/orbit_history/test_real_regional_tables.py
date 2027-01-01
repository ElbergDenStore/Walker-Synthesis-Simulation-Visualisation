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
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.element_sets import read_celestrak_csv
from walkersim.orbit_history.held_tables import write_held
from walkersim.orbit_history.held_tracks import track_satellites
from walkersim.orbit_history.payloads import read_payload_series, read_payloads
from walkersim.orbit_history.repeating_tracks import RepeatingTrack
from walkersim.orbit_history.same_track import write_same_track
from walkersim.orbit_history.sun_and_planes import write_sun_and_planes
from walkersim.orbit_history.walker_beside import BANDS, WALKER_HEIGHT_km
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


def test_hardly_any_low_satellite_holds_a_track_and_none_of_a_large_constellation():
    counts = {row["kind"]: row for row in rows("held_counts")}
    low = [counts[kind] for kind in ("low, Sun-synchronous", "low, other")]
    assert sum(int(row["num_flown"]) for row in low) == 9370
    assert sum(int(row["num_flown_and_held"]) for row in low) == 88
    names = " ".join(row["name"] for row in rows("held_satellites") if row["kind"].startswith("low"))
    for constellation in ("STARLINK", "ONEWEB", "IRIDIUM", "GLOBALSTAR M07", "FLOCK", "LEMUR"):
        assert constellation not in names


def test_glonass_shares_one_track_without_being_pushed_and_the_others_do_not():
    medium = [row for row in rows("held_systems") if row["kind"].startswith("medium")]
    share = {
        (row["name"], row["flown"]): (int(row["num_sats"]), float(row["tracks_within_share"]))
        for row in medium
        if int(row["num_sats"]) > 20
    }
    assert share[("GLONASS", "True")] == (26, 0.57)
    assert share[("GLONASS", "False")] == (92, 0.95)
    assert min(share[(name, "True")][1] for name in ("NAVSTAR", "BEIDOU", "GSAT")) == 0.87

    flown = [row for row in rows("held_satellites") if row["flown"] == "True"]
    glonass = [row for row in flown if "[GLONASS" in row["name"] and row["status_2027"] == "+"]
    longitudes = column(glonass, "track_longitude_deg")
    assert (len(glonass), longitudes.min(), longitudes.max()) == pytest.approx((21, 6.1, 11.7), abs=0.1)
    assert column(glonass, "largest_step_m").max() < 500
    gps = [row for row in flown if row["name"].startswith("NAVSTAR")]
    assert (len(gps), (column(gps, "largest_step_m") > 1000).sum()) == (37, 24)


@pytest.mark.parametrize(
    ("system", "elevation", "num_sats", "south_deg"),
    [("ASBM", 10, 2, 55), ("ASBM", 20, 2, 65), ("Arktika-M", 20, 2, 70), ("Meridian", 20, 5, 40)],
)
def test_few_satellites_on_ellipses_serve_the_cap_around_the_pole(system, elevation, num_sats, south_deg):
    row = service(system, elevation)
    assert int(row["num_sats"]) == num_sats
    assert (float(row["all_around_south_deg"]), float(row["all_around_north_deg"])) == (south_deg, 90)


def test_only_satellites_of_24_hours_serve_one_range_of_longitudes():
    uneven = {row["system"]: float(row["fewest_over_most_by_longitude"]) for row in rows("service")}
    for system in ("Michibiki", "NavIC, four at once", "BeiDou, 24 hours only, four at once"):
        assert uneven[system] == 0
    for system in ("ASBM", "Arktika-M", "Meridian", "EKS", "Shiyan-10 and TJS"):
        assert 0.3 < uneven[system] < 0.6
    for system in ("GPS", "GLONASS", "Galileo", "BeiDou, medium only"):
        assert uneven[f"{system}, four at once"] > 0.9
    assert uneven["O3b"] == 1


def test_seven_satellites_of_two_countries_share_one_track():
    train = [row for row in rows("same_track") if row["turns"] == "237"]
    assert len(train) == 7
    assert {row["owner"] for row in train} == {"ARGN", "IT"}
    assert np.abs(column(train, "beside_first_km")).max() < 2
    behind = column(train, "days_behind_first")
    np.testing.assert_allclose(behind, np.round(behind), atol=0.01)


def test_no_two_groups_of_different_inclination_turn_alike_today():
    pairs = rows("planes_in_step")
    assert {row["planes_alike"] for row in pairs} == {"False"}
    assert np.abs(column(pairs, "planes_drift_deg_per_day")).min() == pytest.approx(0.0155)


def test_all_ellipses_of_12_and_16_hours_are_near_the_critical_inclination():
    ellipses = rows("ellipses_today")
    turns = column(ellipses, "turns_per_day")
    shown = [
        row for row, rate in zip(ellipses, turns, strict=True) if min(abs(rate - 1.5), abs(rate - 2)) < 0.02
    ]
    assert len(shown) == 20
    inclination_deg = column(shown, "inclination_deg")
    assert (inclination_deg.min(), inclination_deg.max()) == (62.7, 65.5)


def test_positions_hold_for_a_day_to_some_kilometres():
    checks = rows("position_checks")
    after_a_day = {
        row["name"]: float(row["distance_km_median"]) for row in checks if row["after_days"] == "1.0"
    }
    far = {name for name, distance_km in after_a_day.items() if distance_km > 1.5}
    assert far == {"XMM-NEWTON"}
    assert after_a_day["XMM-NEWTON"] < 10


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
    assert search.smallest.num_sats == arctic.walker_sats


def test_from_downloaded_files_to_tables(tmp_path):
    """Two satellites on one track, the second a quarter of a turn of the Earth behind, one that drifts, one
    dead, and a piece of debris on the same track."""
    wanted = RepeatingTrack(43, 3, 66.0)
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
    write_sun_and_planes(satellites, today, payloads, tmp_path)

    held = read_rows(tmp_path / "held_satellites.csv")
    assert {(row["name"], row["flown"]) for row in held} == {
        ("PAIR 1", "True"),
        ("PAIR 2", "True"),
        ("OLD 1", "False"),
    }
    (one, other) = read_rows(tmp_path / "same_track.csv")
    assert (one["name"], other["name"]) == ("PAIR 1", "PAIR 2")
    assert float(other["days_behind_first"]) == pytest.approx(behind_days, abs=0.002)
    assert read_rows(tmp_path / "sun_synchronous.csv") == []
