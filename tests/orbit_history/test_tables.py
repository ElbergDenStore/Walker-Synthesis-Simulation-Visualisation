"""The tables, from files of made-up satellites in the two formats that are downloaded."""

import csv
from datetime import datetime, timedelta

import numpy as np
import pytest

from tests.orbit_history.made_up_shells import FIRST_DAY, fly
from walkersim.orbit_history import year_tables
from walkersim.orbit_history.command import main
from walkersim.orbit_history.csv_table import read_rows, write_rows
from walkersim.orbit_history.element_sets import ElementSets, date_text
from walkersim.orbit_history.synchronising import matching_height_m
from walkersim.propagation import walker_delta_orbits

NUM_DAYS = 50
SERIES_COLUMNS = (
    "Satellite_Number,Satellite_Name,Timestamp,Mean_Anomaly,Right_Ascension_of_Node,Argument_of_Perigee,"
    "Eccentricity,Inclination,Mean_Motion"
).split(",")


def write_series(folder, sets: ElementSets, names: list[str]) -> None:
    """Write the sets as the daily files of the public series, in radians."""
    folder.mkdir()
    rows_of_day = {}
    for index in range(len(sets)):
        number = int(sets.satellite[index])
        moment = datetime(1970, 1, 1) + timedelta(days=float(sets.day[index]))
        angles = (
            sets.mean_anomaly_deg,
            sets.node_deg,
            sets.argument_of_perigee_deg,
        )
        row = [number, names[number], moment.isoformat(" "), *(np.radians(angle[index]) for angle in angles)]
        row += [sets.eccentricity[index], np.radians(sets.inclination_deg[index])]
        row += [sets.mean_motion_turns_per_day[index] * 2 * np.pi / 1440]
        rows_of_day.setdefault(int(sets.day[index]), []).append(row)
    for day, rows in rows_of_day.items():
        name = f"full_data_{date_text(day)}_{date_text(day + 1)}_space_track_data.csv"
        with (folder / name).open("w", newline="") as file:
            csv.writer(file).writerows([SERIES_COLUMNS, *rows])


def write_quiet_sun(path) -> None:
    lines = [f"{date_text(FIRST_DAY + day)},5,{150 + day},OBS" for day in range(NUM_DAYS)]
    path.write_text("\n".join(["DATE,AP_AVG,F10.7_OBS,F10.7_DATA_TYPE", *lines]) + "\n")


def test_a_made_up_year_gives_back_what_was_put_in(tmp_path, monkeypatch):
    """Two shells whose planes are 30 degrees apart each, those of the second 10 degrees further east, at the
    height at which they stay there; a group without engine; and a Starlink satellite that only falls."""
    matching_m = float(matching_height_m(547e3, 53.05, 53.22))
    first = walker_delta_orbits(547e3, 53.05, num_planes=12, sats_per_plane=3, phasing=1)
    second = [
        type(orbit)(
            orbit.radius_m,
            orbit.inclination_rad,
            orbit.ascending_node_rad + np.radians(10),
            orbit.argument_of_latitude_rad,
        )
        for orbit in walker_delta_orbits(matching_m, 53.22, num_planes=12, sats_per_plane=3, phasing=1)
    ]
    flock = walker_delta_orbits(506e3, 97.4, num_planes=1, sats_per_plane=5, phasing=0)
    fallen = walker_delta_orbits(530e3, 53.05, num_planes=1, sats_per_plane=2, phasing=0)
    drag = np.concatenate([np.zeros(72), np.full(5, 3e-4), np.full(2, 6e-4)])
    names = ["STARLINK-1"] * 72 + ["FLOCK 4Q 1"] * 5 + ["STARLINK-2"] * 2
    write_series(tmp_path / "series", fly([*first, *second, *flock, *fallen], NUM_DAYS, drag), names)
    write_quiet_sun(tmp_path / "SW-All.csv")
    monkeypatch.setattr(year_tables, "DAYS", np.arange(FIRST_DAY, FIRST_DAY + NUM_DAYS))
    monkeypatch.setattr(year_tables, "LEAST_SATS", {"STARLINK": 30})

    assert main([str(tmp_path), "--output", str(tmp_path / "out"), "--only", "year"]) == 0
    shells = read_rows(tmp_path / "out/shells_year.csv")
    assert [(row["num_stayed"], row["num_planes"]) for row in shells] == [("36", "12")] * 2
    assert all(float(row["moved_all_year_p95_deg"]) < 0.05 for row in shells)
    assert all(float(row["plane_distance_change_max_deg"]) < 1e-3 for row in shells)
    assert all(float(row["plane_ahead_any_day_max_deg"]) < 0.05 for row in shells)
    assert all(row["num_in_place_last"] == "36" for row in shells)

    (pair,) = read_rows(tmp_path / "out/shell_pairs.csv")
    east_of_first = 10 if pair["first"].startswith("547") else 20
    assert float(pair["offset_of_planes_first_deg"]) == pytest.approx(east_of_first, abs=0.02)
    assert abs(float(pair["planes_moved_deg"])) < 0.02
    assert float(pair["offset_of_planes_last_deg"]) == pytest.approx(
        float(pair["offset_of_planes_first_deg"]), abs=0.02
    )

    groups = {row["group"]: row for row in read_rows(tmp_path / "out/left_alone_satellites.csv")}
    assert {name: row["num_sats"] for name, row in groups.items()} == {
        "Flock 4Q": "5",
        "Starlink, not pushed": "2",
    }
    assert float(groups["Flock 4Q"]["rate_max"]) == pytest.approx(1, abs=0.01)
    seen = read_rows(tmp_path / "out/seen.csv")
    assert max(float(row["mean_28_days"]) for row in seen if float(row["latitude_deg"]) > 70) == 0


def write_today(path, sets: ElementSets) -> None:
    """Write the last set of each satellite as CelesTrak does."""
    lines = [
        "NORAD_CAT_ID,EPOCH,MEAN_MOTION,ECCENTRICITY,INCLINATION,RA_OF_ASC_NODE,ARG_OF_PERICENTER,MEAN_ANOMALY"
    ]
    for index in np.flatnonzero(np.append(np.diff(sets.satellite) != 0, True)):
        moment = datetime(1970, 1, 1) + timedelta(days=float(sets.day[index]))
        numbers = (
            sets.mean_motion_turns_per_day,
            sets.eccentricity,
            sets.inclination_deg,
            sets.node_deg,
            sets.argument_of_perigee_deg,
            sets.mean_anomaly_deg,
        )
        values = ",".join(str(number[index]) for number in numbers)
        lines.append(f"{100_000 + sets.satellite[index]},{moment.isoformat()},{values}")
    path.write_text("\n".join(lines))


def test_todays_shells_come_from_celestraks_file(tmp_path):
    sets = fly(walker_delta_orbits(1200e3, 87.9, num_planes=6, sats_per_plane=5, phasing=0), 1)
    sets.day[sets.satellite == 29] -= 30  # one satellite of which nothing was heard for a month
    write_today(tmp_path / "today_madeup.csv", sets)
    assert main([str(tmp_path), "--output", str(tmp_path), "--only", "today"]) == 0
    shell, elsewhere, too_old = read_rows(tmp_path / "shells_today.csv")
    assert (shell["shell"], shell["num_sats"]) == ("1200.0 km, 87.9°", "29")
    assert (shell["num_planes"], shell["sats_per_plane_max"]) == ("6", "5")
    assert float(shell["plane_distance_max_deg"]) == pytest.approx(60, abs=0.01)
    assert (elsewhere["shell"], elsewhere["num_sats"]) == ("elsewhere", "0")
    assert (too_old["shell"], too_old["num_sats"]) == ("without a recent set", "1")


def test_a_constellation_without_a_shell_has_all_its_satellites_elsewhere(tmp_path):
    write_today(tmp_path / "today_few.csv", fly(walker_delta_orbits(1200e3, 87.9, 2, 3, 0), 1))
    assert main([str(tmp_path), "--output", str(tmp_path), "--only", "today"]) == 0
    elsewhere, _ = read_rows(tmp_path / "shells_today.csv")
    assert (elsewhere["shell"], elsewhere["num_sats"]) == ("elsewhere", "6")


def test_a_table_without_rows_is_read_as_such(tmp_path):
    assert read_rows(write_rows(tmp_path / "empty.csv", [], "Nothing.")) == []


def test_without_downloaded_files_the_command_says_what_is_missing(tmp_path, capsys):
    assert main([str(tmp_path), "--output", str(tmp_path)]) == 1
    assert "today_*.csv" in capsys.readouterr().err
