"""The tables of the year of element sets, 1 May 2024 to 30 March 2025: how shells held together, and what
drag did.

`write_year` reads the series once and writes every table. Movements are counted from 2 May 2024, eight days
before the storm of 10 and 11 May.
"""

from itertools import combinations
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history import synchronising
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import DailyElements, daily_elements
from walkersim.orbit_history.drag_tables import left_alone_rows
from walkersim.orbit_history.element_sets import date_text, day_number
from walkersim.orbit_history.ground_tracks import (
    crossing_longitudes_deg,
    first_crossing_of_day_deg,
    largest_gap_deg,
    nearest_repeat,
    satellites_seen,
)
from walkersim.orbit_history.height_loss import days_between_changes
from walkersim.orbit_history.in_step import moved_within_plane_deg, percentiles_by_day
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit, time_in_view
from walkersim.orbit_history.shells import plane_nodes_deg
from walkersim.orbit_history.solar_activity import read_solar_activity
from walkersim.orbit_history.space_track_series import read_series
from walkersim.orbit_history.today_tables import plane_columns, spread_columns
from walkersim.orbit_history.year_shells import (
    StationedShell,
    drift_between,
    offset_of_planes_deg,
    stationed_shells,
)

DAYS = np.arange(day_number("2024-05-01"), day_number("2025-03-31"))
FIRST_DAY = 1
LEAST_SATS = {"STARLINK": 100, "ONEWEB": 40, "IRIDIUM": 40}
"""Constellations by how their satellites' names begin, and how many must stay in a shell for it to count."""
WITHOUT_ENGINE = "FLOCK"
"""Imaging satellites that are all alike and have no engine."""
TRACK_DAYS = 28
LONGEST_CYCLE_DAYS = 7
SEEN_LATITUDES_deg = np.arange(0, 76, 5.0)
SEEN_LONGITUDES_deg = np.arange(-180, 180, 10.0)
NEARLY_REPEATS_deg = 0.1
"""A track that comes back this near to the one of the day before nearly repeats."""
TRACK_BIN_deg = 1.0
"""Satellites whose tracks are less than this apart are taken together."""
MIN_ELEVATIONS_deg = {"STARLINK": 25.0, "IRIDIUM": 10.0, "ONEWEB": 25.0}


def write_year(series_folder: Path, sun_file: Path, output: Path) -> list[Path]:
    """Calculate all tables from the series of element sets, and return their paths."""
    sets, names = read_series(series_folder, [*LEAST_SATS, WITHOUT_ENGINE])
    daily = daily_elements(sets, DAYS)
    name_of = np.array([names[number] for number in daily.satellite])
    parts = {
        prefix: daily.of_satellites(np.char.startswith(name_of, prefix))
        for prefix in (*LEAST_SATS, WITHOUT_ENGINE)
    }
    shells = [
        shell
        for prefix, least_sats in LEAST_SATS.items()
        for shell in stationed_shells(prefix, parts[prefix], FIRST_DAY, least_sats)
    ]
    sun = read_solar_activity(sun_file, DAYS[:-1])
    alone_days, alone_sats = left_alone_rows(parts[WITHOUT_ENGINE], parts["STARLINK"], sun, FIRST_DAY)
    tables = {
        "shells_year": (
            [_shell_row(shell) for shell in shells],
            "One shell, 1 May 2024 to 30 March 2025, satellites on station only.",
        ),
        "shell_days": (
            [row for shell in shells for row in _day_rows(shell)],
            "One shell on one day, at midnight UTC. Movements count from 2 May 2024.",
        ),
        "shell_pairs": (
            _pair_rows(shells),
            "Two shells of one constellation: how the second moved against the first.",
        ),
        "left_alone_days": (
            alone_days,
            "Satellites that nobody pushes, on one day: the height they lose until the next, and the Sun.",
        ),
        "left_alone_satellites": (
            alone_sats,
            "Satellites that nobody pushes: what of their loss is common.",
        ),
        "seen": (
            [row for shell in shells if shell.constellation != "ONEWEB" for row in _seen_rows(shell)],
            "Satellites of one shell in view of a place, 1 May 2024 and the 28 days from then.",
        ),
        "seen_from_tracks": (
            [row for shell in shells if _nearly_repeats_daily(shell) for row in _from_tracks_rows(shell)],
            "Satellites of one shell in view of a place, mean over 28 days from 1 May 2024, calculated from "
            "the longitudes of its ground tracks alone. To compare with mean_28_days in seen.csv.",
        ),
    }
    return [write_rows(output / f"{name}.csv", rows, about) for name, (rows, about) in tables.items()]


def _shell_row(shell: StationedShell) -> Row:
    """Return what a shell did over the year, in one row."""
    along_30_days = np.abs(moved_within_plane_deg(shell.places_deg, shell.plane, 30))
    moved = np.abs(shell.moved_along_orbit_deg()[-1])
    planes_moved = np.abs(shell.plane_distance_change_deg())
    height_error_m = shell.daily.orbit_height_m - shell.shell.orbit_height_m
    changes = days_between_changes(shell.daily.orbit_height_m)
    planes_ahead = np.abs(shell.planes_ahead_deg())
    repeat = nearest_repeat(shell.rates.turns_per_day, LONGEST_CYCLE_DAYS)
    j2_rate = node_drift_deg_per_day(
        EARTH_RADIUS_EQUATOR_m + shell.shell.orbit_height_m, 0, shell.shell.inclination_deg
    )
    return (
        {
            "constellation": shell.constellation,
            "shell": shell.shell.name,
            "orbit_height_km": round(shell.shell.orbit_height_m / 1000, 2),
            "inclination_deg": round(shell.shell.inclination_deg, 3),
            "num_first": int(shell.num_on_station[FIRST_DAY]),
            "num_last": int(shell.num_on_station[-1]),
            "num_stayed": shell.num_that_stayed,
            "num_in_place_last": shell.num_in_place_on_last_day(),
            "node_of_first_plane_deg": round(_node_of_first_plane_deg(shell), 1),
        }
        | plane_columns(shell.daily.node_deg[FIRST_DAY])
        | spread_columns("height_m", height_error_m, 0)
        | {
            "days_between_rises": round(changes.rises, 1),
            "days_between_falls": round(changes.falls, 1),
            "moved_in_plane_30_days_median_deg": _percentile(along_30_days, 50, 3),
            "moved_in_plane_30_days_p95_deg": _percentile(along_30_days, 95, 3),
            "moved_all_year_median_deg": _percentile(moved, 50, 3),
            "moved_all_year_p95_deg": _percentile(moved, 95, 3),
            "share_moved_over_2_deg": round(float((moved[np.isfinite(moved)] > 2).mean()), 3),
            "plane_ahead_last_day_max_deg": _percentile(planes_ahead[-1], 100, 3),
            "plane_ahead_any_day_max_deg": _percentile(planes_ahead, 100, 3),
            "plane_ahead_first_to_last_month_max_deg": _percentile(
                np.abs(shell.planes_ahead_from_first_to_last_month_deg()), 100, 3
            ),
            "plane_distance_change_median_deg": _percentile(planes_moved[-1], 50, 4),
            "plane_distance_change_max_deg": _percentile(planes_moved, 100, 4),
            "node_rate_deg_per_day": round(shell.rates.node_deg_per_day, 5),
            "node_rate_J2_deg_per_day": round(float(j2_rate), 5),
            "turns_per_day": round(shell.rates.turns_per_day, 5),
            "repeat_days": repeat.days,
            "repeat_turns": repeat.turns,
            "repeat_miss_deg": round(repeat.miss_deg, 3),
            "widest_gap_of_track_deg": round(_widest_gap_deg(shell), 1),
        }
    )


def _node_of_first_plane_deg(shell: StationedShell) -> float:
    """Return where the plane with the smallest node crossed the equator on the first day. For a shell of one
    plane, as OneWeb's, it says where that plane stands among the others."""
    return float(plane_nodes_deg(shell.daily.node_deg[FIRST_DAY], shell.plane).min())


def _percentile(values: np.ndarray, percent: float, decimals: int) -> float | str:
    known = values[np.isfinite(values)]
    return round(float(np.percentile(known, percent)), decimals) if len(known) else ""


def _widest_gap_deg(shell: StationedShell) -> float:
    """Return the widest stretch of the equator that one satellite does not cross within 28 days: the middle
    one of the satellites that were on station all that time."""
    weeks = shell.daily.of_days(slice(FIRST_DAY, FIRST_DAY + TRACK_DAYS))
    stayed = np.flatnonzero(np.isfinite(weeks.node_deg).all(axis=0))
    return float(
        np.median([largest_gap_deg(crossing_longitudes_deg(weeks, satellite)) for satellite in stayed])
    )


def _day_rows(shell: StationedShell) -> list[Row]:
    height_error_m = percentiles_by_day(
        shell.daily.orbit_height_m - shell.shell.orbit_height_m, (5, 50, 95)
    ).round(1)
    moved = percentiles_by_day(np.abs(shell.moved_along_orbit_deg()), (50, 95)).round(4)
    planes_turned = shell.planes_turned_deg().round(3)
    plane_change = percentiles_by_day(np.abs(shell.plane_distance_change_deg()), (100,)).round(4)
    return [
        {
            "constellation": shell.constellation,
            "shell": shell.shell.name,
            "date": date_text(day),
            "num_on_station": int(shell.num_on_station[index]),
            "height_m_p5": height_error_m[index, 0],
            "height_m_median": height_error_m[index, 1],
            "height_m_p95": height_error_m[index, 2],
            "moved_median_deg": moved[index, 0],
            "moved_p95_deg": moved[index, 1],
            "planes_turned_deg": planes_turned[index],
            "plane_distance_change_max_deg": plane_change[index, 0],
        }
        for index, day in enumerate(shell.daily.day)
        if shell.num_on_station[index]
    ]


def _pair_rows(shells: list[StationedShell]) -> list[Row]:
    rows = []
    for first, second in combinations(shells, 2):
        if first.constellation != second.constellation:
            continue
        drift = drift_between(first, second)
        predicted = synchronising.plane_drift_deg_per_day(
            first.shell.orbit_height_m,
            first.shell.inclination_deg,
            second.shell.orbit_height_m,
            second.shell.inclination_deg,
        )
        rows.append(
            {
                "constellation": first.constellation,
                "first": first.shell.name,
                "second": second.shell.name,
                "planes_drift_deg_per_day": round(drift.planes_deg_per_day, 5),
                "planes_drift_J2_deg_per_day": round(predicted, 5),
                "planes_moved_deg": round(float(drift.planes_moved_deg[-1]), 2),
                "days": len(DAYS) - 1 - FIRST_DAY,
                "slip_along_orbit_deg_per_day": round(drift.slip_deg_per_day, 3),
                "offset_of_planes_first_deg": _offset(first, second, FIRST_DAY),
                "offset_of_planes_last_deg": _offset(first, second, -1),
            }
        )
    return rows


def _offset(first: StationedShell, second: StationedShell, day: int) -> float | str:
    """Return the offset of evenly spread planes, or nothing for a shell that is a single plane."""
    offset = offset_of_planes_deg(first, second, day)
    return round(offset, 3) if np.isfinite(offset) and first.plane.max() > 0 else ""


def _seen_rows(shell: StationedShell) -> list[Row]:
    weeks: DailyElements = shell.daily.of_days(slice(0, TRACK_DAYS))
    min_elevation_deg = MIN_ELEVATIONS_deg[shell.constellation]
    seen = satellites_seen(
        weeks, SEEN_LATITUDES_deg, SEEN_LONGITUDES_deg, min_elevation_deg, sample_time_s=60
    )
    return [
        {
            "constellation": shell.constellation,
            "shell": shell.shell.name,
            "min_elevation_deg": min_elevation_deg,
            "latitude_deg": latitude,
            "longitude_deg": longitude,
            "mean_first_day": round(float(seen.mean[0, row, column]), 4),
            "mean_28_days": round(float(seen.mean[:, row, column].mean()), 4),
            "fewest_28_days": int(seen.fewest[:, row, column].min()),
        }
        for row, latitude in enumerate(SEEN_LATITUDES_deg)
        for column, longitude in enumerate(SEEN_LONGITUDES_deg)
    ]


def _nearly_repeats_daily(shell: StationedShell) -> bool:
    repeat = nearest_repeat(shell.rates.turns_per_day, 1)
    return shell.constellation != "ONEWEB" and repeat.miss_deg < NEARLY_REPEATS_deg


def _from_tracks_rows(shell: StationedShell) -> list[Row]:
    """Add up how long each satellite is in view of each longitude if its track of every day closed.

    The same as `_seen_rows` in another way: there every satellite is flown with SGP4, here only the longitude
    at which it crosses the equator is taken from its orbit, and the rest is `repeating_tracks`.
    """
    weeks = shell.daily.of_days(slice(0, TRACK_DAYS))
    min_elevation_deg = MIN_ELEVATIONS_deg[shell.constellation]
    track = RepeatingOrbit(round(shell.rates.turns_per_day), 1, shell.shell.inclination_deg)
    crossings_deg = first_crossing_of_day_deg(weeks)
    bins_deg = np.arange(0, 360, TRACK_BIN_deg)
    days_in_bin, _ = np.histogram(
        crossings_deg[np.isfinite(crossings_deg)] % 360, bins=np.append(bins_deg, 360.0)
    )
    rows = []
    for longitude in SEEN_LONGITUDES_deg:
        east_of_crossing_deg = longitude - (bins_deg + TRACK_BIN_deg / 2)
        share = time_in_view(track, SEEN_LATITUDES_deg, east_of_crossing_deg, min_elevation_deg)
        seen = share @ days_in_bin / TRACK_DAYS
        rows += [
            {
                "constellation": shell.constellation,
                "shell": shell.shell.name,
                "min_elevation_deg": min_elevation_deg,
                "latitude_deg": latitude,
                "longitude_deg": longitude,
                "mean_28_days_from_tracks": round(float(seen[row]), 4),
            }
            for row, latitude in enumerate(SEEN_LATITUDES_deg)
        ]
    return sorted(rows, key=lambda row: (row["latitude_deg"], row["longitude_deg"]))
