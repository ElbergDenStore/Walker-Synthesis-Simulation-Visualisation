"""The shells that constellations have today, from CelesTrak's file of each: `shells_today.csv`.

One moment says where satellites are, not whether they stay. So "in the shell" here means within 1 km and 0.05
degrees of it at that moment; a satellite that is just passing through counts too. The moment is the middle
one of all element sets of a file, and each satellite is brought to it from its latest set.
"""

from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import DailyElements, latest_elements
from walkersim.orbit_history.element_sets import date_text, read_celestrak_csv
from walkersim.orbit_history.shells import (
    HEIGHT_WINDOW_m,
    INCLINATION_WINDOW_deg,
    Shell,
    distances_between_planes_deg,
    find_shells,
    plane_nodes_deg,
    planes_from_nodes,
)
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day

LEAST_SHARE_IN_SHELL = 0.01
LEAST_SATS_IN_SHELL = 20
"""Fewer satellites close together are called a group on its way, not a shell; whichever of the two is
more."""


def write_today(folder: Path, output: Path) -> list[Path]:
    """Read `today_<name>.csv` of every constellation in a folder, and write its shells."""
    paths = sorted(folder.glob("today_*.csv"))
    if not paths:
        raise FileNotFoundError(f"{folder} has no file today_*.csv")
    rows = [row for path in paths for row in shells_of(path.stem.removeprefix("today_"), path)]
    about = (
        "One shell of a constellation today. Satellites outside every shell are in the row 'elsewhere', "
        "those without an element set of the last days in the row below it. "
        "Distances between planes are in degrees of node, from each plane to the next one east."
    )
    return [write_rows(output / "shells_today.csv", rows, about)]


def shells_of(constellation: str, path: Path) -> list[Row]:
    """Return a row per shell of a constellation, one for the satellites that are elsewhere, and one for those
    whose latest set is too old to say where they are (`LONGEST_GAP_DAYS`)."""
    sets = read_celestrak_csv(path).in_order()
    day = float(np.median(sets.day))
    daily = latest_elements(sets, day)
    num_sats = len(daily.satellite)
    least_sats = max(LEAST_SATS_IN_SHELL, int(LEAST_SHARE_IN_SHELL * num_sats))
    shells = find_shells(daily.orbit_height_m[0], daily.inclination_deg[0], least_sats)
    about = {"constellation": constellation, "date": date_text(day)}
    rows = [about | _shell_row(daily, shell) for shell in shells]
    num_elsewhere = num_sats - sum(shell.num_sats for shell in shells)
    num_too_old = len(np.unique(sets.satellite)) - num_sats
    empty = dict.fromkeys(SHELL_COLUMNS, "")
    return [
        *rows,
        about | empty | {"shell": "elsewhere", "num_sats": num_elsewhere},
        about | empty | {"shell": "without a recent set", "num_sats": num_too_old},
    ]


def _shell_row(daily: DailyElements, shell: Shell) -> Row:
    is_member = (np.abs(daily.orbit_height_m[0] - shell.orbit_height_m) <= HEIGHT_WINDOW_m) & (
        np.abs(daily.inclination_deg[0] - shell.inclination_deg) <= INCLINATION_WINDOW_deg
    )
    return (
        {"shell": shell.name, "num_sats": shell.num_sats}
        | spread_columns("height_m", daily.orbit_height_m[0, is_member] - shell.orbit_height_m, 0)
        | plane_columns(daily.node_deg[0, is_member])
        | {
            "node_rate_deg_per_day": round(
                float(
                    node_drift_deg_per_day(
                        EARTH_RADIUS_EQUATOR_m + shell.orbit_height_m, 0, shell.inclination_deg
                    )
                ),
                4,
            ),
            "turning_rate_deg_per_day": round(
                float(turning_rate_deg_per_day(shell.orbit_height_m, shell.inclination_deg)), 1
            ),
        }
    )


def spread_columns(name: str, values: np.ndarray, decimals: int) -> dict[str, float]:
    """Return the 5th and the 95th percentile as columns."""
    low, high = np.nanpercentile(values, (5, 95))
    return {f"{name}_p5": round(float(low), decimals), f"{name}_p95": round(float(high), decimals)}


def plane_columns(node_deg: np.ndarray) -> dict[str, float]:
    """Return how many planes there are, and how evenly they are spread around the equator."""
    plane = planes_from_nodes(node_deg)
    if plane.max() < 0:
        return dict.fromkeys(_PLANE_COLUMNS, 0)
    distances = distances_between_planes_deg(plane_nodes_deg(node_deg, plane))
    sats_in_plane = np.bincount(plane[plane >= 0])
    values = (
        len(distances),
        int(np.median(sats_in_plane)),
        int(sats_in_plane.min()),
        int(sats_in_plane.max()),
        *(round(float(value), 3) for value in (np.median(distances), distances.min(), distances.max())),
    )
    return dict(zip(_PLANE_COLUMNS, values, strict=True))


_PLANE_COLUMNS = (
    "num_planes",
    "sats_per_plane_median",
    "sats_per_plane_min",
    "sats_per_plane_max",
    "plane_distance_median_deg",
    "plane_distance_min_deg",
    "plane_distance_max_deg",
)
SHELL_COLUMNS = (
    "shell",
    "num_sats",
    "height_m_p5",
    "height_m_p95",
    *_PLANE_COLUMNS,
    "node_rate_deg_per_day",
    "turning_rate_deg_per_day",
)
"""Those of `_shell_row`, for the rows that are not a shell."""
